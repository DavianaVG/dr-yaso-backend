from html import escape
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from dotenv import load_dotenv
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi_mail import ConnectionConfig, FastMail, MessageSchema, MessageType
from jose import ExpiredSignatureError, JWTError, jwt
from sqlalchemy.orm import Session

from app import database, models, schemas
from app.dependencies import get_current_user
from app.security import ALGORITHM, SECRET_KEY, get_password_hash, verify_password

load_dotenv()

conf = ConnectionConfig(
    MAIL_USERNAME=os.getenv("MAIL_USERNAME"),
    MAIL_PASSWORD=os.getenv("MAIL_PASSWORD"),
    MAIL_FROM=os.getenv("MAIL_FROM"),
    MAIL_PORT=int(os.getenv("MAIL_PORT", 587)),
    MAIL_SERVER=os.getenv("MAIL_SERVER"),
    MAIL_STARTTLS=True,
    MAIL_SSL_TLS=False,
    USE_CREDENTIALS=True,
)

router = APIRouter(prefix="/api/auth", tags=["Autenticación y Perfil"])
RESET_PAGE_URL = os.getenv(
    "FRONTEND_RESET_URL",
    "http://127.0.0.1:5500/frontend/reset-password.html",
)


async def send_recovery_email(fast_mail: FastMail, message: MessageSchema) -> None:
    try:
        await fast_mail.send_message(message)
        print("Correo de recuperación enviado con éxito")
    except Exception as error:
        print(f"Error al enviar correo SMTP: {error}")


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


@router.post("/forgot-password")
def forgot_password(
    data: schemas.ForgotPasswordRequestSchema,
    background_tasks: BackgroundTasks,
    db: Session = Depends(database.get_db),
):
    user = db.query(models.User).filter(models.User.email == data.email).first()
    response = {
        "message": "Si el correo está registrado, se enviará un enlace de recuperación."
    }
    if not user:
        return response

    expiration = datetime.now(timezone.utc) + timedelta(minutes=15)
    token = jwt.encode(
        {"sub": str(user.id), "type": "password_reset", "exp": expiration},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    reset_link = f"{RESET_PAGE_URL}?token={quote(token, safe='')}"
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
        recipients=[str(data.email)],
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
