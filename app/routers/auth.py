from html import escape
import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Literal
from urllib.parse import quote, urlencode, urlsplit

from dotenv import load_dotenv
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi_mail import ConnectionConfig, FastMail, MessageSchema, MessageType
from jose import ExpiredSignatureError, JWTError, jwt
from fastapi.responses import RedirectResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import database, email_service, models, schemas
from app.email_service import OFFICIAL_MAIL_FROM, obtener_app_url
from app.dependencies import get_current_user
from app.security import (
    ALGORITHM,
    SECRET_KEY,
    create_access_token,
    get_password_hash,
    verify_password,
)

load_dotenv()

conf = ConnectionConfig(
    MAIL_USERNAME=os.getenv("MAIL_USERNAME"),
    MAIL_PASSWORD=os.getenv("MAIL_PASSWORD"),
    MAIL_FROM=OFFICIAL_MAIL_FROM,
    MAIL_PORT=int(os.getenv("MAIL_PORT", 587)),
    MAIL_SERVER=os.getenv("MAIL_SERVER"),
    MAIL_STARTTLS=True,
    MAIL_SSL_TLS=False,
    USE_CREDENTIALS=True,
)

router = APIRouter(prefix="/api/auth", tags=["Autenticación y Perfil"])
EMAIL_VERIFICATION_EXPIRE_HOURS = 24


def _crear_token_correo(user: models.User, tipo: str) -> str:
    token_id = secrets.token_urlsafe(32)
    user.email_verification_token_id = token_id
    return create_access_token(
        data={
            "sub": str(user.id),
            "email": user.email,
            "type": tipo,
            "jti": token_id,
        },
        expires_delta=timedelta(hours=EMAIL_VERIFICATION_EXPIRE_HOURS),
    )


def crear_token_verificacion_correo(user: models.User) -> str:
    return _crear_token_correo(user, "email_verification")


def crear_token_establecer_contrasena(user: models.User) -> str:
    return _crear_token_correo(user, "initial_password")


def _decodificar_token_correo(
    token: str,
    tipo_esperado: str,
) -> tuple[int, str, str]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") != tipo_esperado:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Token no válido para esta operación.",
            )
        user_id = int(payload["sub"])
        email = payload["email"]
        if not isinstance(email, str) or not email:
            raise ValueError("El token no contiene un correo válido.")
        token_id = payload.get("jti")
        if token_id is None:
            token_id = hashlib.sha256(token.encode("utf-8")).hexdigest()
        if not isinstance(token_id, str) or not token_id:
            raise ValueError("El token no contiene un identificador válido.")
        return user_id, email, token_id
    except ExpiredSignatureError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El enlace de confirmación ha expirado.",
        ) from error
    except HTTPException:
        raise
    except (KeyError, TypeError, ValueError, JWTError) as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enlace de confirmación no válido.",
        ) from error


def decodificar_token_verificacion_correo(token: str) -> tuple[int, str, str]:
    return _decodificar_token_correo(token, "email_verification")


def decodificar_token_establecer_contrasena(
    token: str,
) -> tuple[int, str, str]:
    return _decodificar_token_correo(token, "initial_password")


def crear_url_confirmacion_correo(token: str) -> str:
    return crear_url_frontend_verificacion(token)


def crear_url_establecer_contrasena(token: str) -> str:
    return crear_url_frontend_verificacion(token, accion="set-password")


def crear_url_frontend_verificacion(
    token: str,
    accion: Literal["login", "set-password"] = "login",
) -> str:
    frontend_url = obtener_app_url()
    query = urlencode({"action": accion, "token": token})
    return f"{frontend_url}/index.html?{query}"


@router.get("/confirmar-correo")
def confirmar_correo(token: str) -> RedirectResponse:
    return RedirectResponse(
        url=crear_url_frontend_verificacion(token),
        status_code=status.HTTP_303_SEE_OTHER,
        headers={"Referrer-Policy": "no-referrer"},
    )


@router.get("/establecer-contrasena")
def redirigir_establecer_contrasena(token: str) -> RedirectResponse:
    return RedirectResponse(
        url=crear_url_frontend_verificacion(token, accion="set-password"),
        status_code=status.HTTP_303_SEE_OTHER,
        headers={"Referrer-Policy": "no-referrer"},
    )


@router.post("/establecer-contrasena")
def establecer_contrasena(
    data: schemas.EstablecerContrasenaSchema,
    db: Session = Depends(database.get_db),
):
    user_id, email, token_id = decodificar_token_establecer_contrasena(data.token)
    updated_users = db.query(models.User).filter(
        models.User.id == user_id,
        models.User.email == email,
        models.User.role == models.UserRole.VOLUNTARIO,
        models.User.is_active.is_(False),
        models.User.email_verification_token_id == token_id,
    ).update(
        {
            models.User.hashed_password: get_password_hash(data.new_password),
            models.User.is_active: True,
            models.User.email_verification_token_id: f"used:{token_id}",
        },
        synchronize_session=False,
    )
    updated_volunteers = db.query(models.Voluntario).filter(
        models.Voluntario.user_id == user_id,
        models.Voluntario.activo.is_(True),
        models.Voluntario.estatus_operativo == models.EstatusOperativo.PENDIENTE,
    ).update(
        {models.Voluntario.estatus_operativo: models.EstatusOperativo.ACTIVO},
        synchronize_session=False,
    )
    if updated_users != 1 or updated_volunteers != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El enlace no es válido, ya fue utilizado o la cuenta no está pendiente.",
        )

    db.commit()

    return {
        "message": "Contraseña establecida y cuenta activada.",
        "email": email,
    }


async def send_recovery_email(fast_mail: FastMail, message: MessageSchema) -> None:
    await fast_mail.send_message(message)


@router.post("/change-password")
def change_password(
    data: schemas.ChangePasswordSchema,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    if not verify_password(data.old_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña actual es incorrecta",
        )

    current_user.hashed_password = get_password_hash(data.new_password)
    db.commit()
    return {"message": "Contraseña actualizada exitosamente"}


@router.post("/recuperar-contrasena")
@router.post("/forgot-password", include_in_schema=False)
def forgot_password(
    data: schemas.ForgotPasswordRequestSchema,
    background_tasks: BackgroundTasks,
    db: Session = Depends(database.get_db),
):
    user = db.query(models.User).filter(
        func.lower(models.User.email) == str(data.email).strip().lower()
    ).first()
    response = {
        "message": (
            "Si el correo existe en nuestro sistema, recibirás un enlace de recuperación."
        )
    }
    if not user:
        return response

    expiration = datetime.now(timezone.utc) + timedelta(minutes=15)
    token = jwt.encode(
        {"sub": str(user.id), "type": "password_reset", "exp": expiration},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    reset_link = (
        f"{obtener_app_url()}/reset-password.html"
        f"?token={quote(token, safe='')}"
    )
    escaped_reset_link = escape(reset_link, quote=True)
    html_content = f"""
    <h3>Restablecimiento de Contraseña - Doctor Yaso</h3>
    <p>Hemos recibido una solicitud para cambiar tu contraseña.</p>
    <p>Haz clic en el siguiente enlace para continuar:</p>
    <p><a href="{escaped_reset_link}" style="background-color: #0284c7; color: white; padding: 10px 15px; text-decoration: none; border-radius: 5px;">
        Restablecer Contraseña
    </a></p>
    <p>Si no puedes hacer clic en el botón, copia y pega este enlace en tu navegador:</p>
    <p>{escaped_reset_link}</p>
    <p>El enlace vence en 15 minutos. Si no solicitaste este cambio, ignora este correo.</p>
    """

    message = MessageSchema(
        subject="Doctor Yaso - Restablecimiento de Contraseña",
        recipients=[user.email],
        body=html_content,
        subtype=MessageType.html,
    )
    fast_mail = FastMail(conf)
    background_tasks.add_task(send_recovery_email, fast_mail, message)
    return response


@router.post("/reset-password")
def reset_password(
    data: schemas.ResetPasswordSchema,
    db: Session = Depends(database.get_db),
):
    try:
        payload = jwt.decode(data.token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") != "password_reset":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Token no válido para recuperación de contraseña",
            )
        user_id = int(payload["sub"])
    except ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El token de recuperación ha expirado",
        )
    except (KeyError, TypeError, ValueError, JWTError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token inválido",
        )

    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")

    if verify_password(data.new_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La nueva contraseña no puede ser igual a una contraseña utilizada previamente",
        )

    user.hashed_password = get_password_hash(data.new_password)
    db.commit()
    return {"message": "Contraseña restablecida exitosamente"}
