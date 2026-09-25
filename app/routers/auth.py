from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from jose import ExpiredSignatureError, JWTError, jwt
from sqlalchemy.orm import Session

from app import database, models, schemas
from app.dependencies import get_current_user
from app.security import ALGORITHM, SECRET_KEY, get_password_hash, verify_password

router = APIRouter(prefix="/api/auth", tags=["Autenticación y Perfil"])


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
    db: Session = Depends(database.get_db),
):
    user = db.query(models.User).filter(models.User.email == data.email).first()
    response = {
        "message": "Si el correo está registrado, se enviará un enlace de recuperación."
    }
    if not user:
        return response

    expiration = datetime.now(timezone.utc) + timedelta(minutes=15)
    response["reset_token"] = jwt.encode(
        {"sub": str(user.id), "type": "password_reset", "exp": expiration},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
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

    user.hashed_password = get_password_hash(data.new_password)
    db.commit()
    return {"message": "Contraseña restablecida exitosamente"}
