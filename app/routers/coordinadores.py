from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import database, models, schemas
from app.dependencies import get_current_user
from app.security import get_password_hash

router = APIRouter(
    prefix="/api/coordinadores",
    tags=["Gestión de Coordinadores Generales"],
)


def require_coordinador_general(
    current_user: models.User = Depends(get_current_user),
) -> models.User:
    if current_user.role != models.UserRole.COORDINADOR_GENERAL:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acceso restringido a Coordinadores Generales",
        )
    return current_user


@router.get("/", response_model=list[schemas.UserResponseSchema])
def listar_coordinadores(
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(require_coordinador_general),
):
    return db.query(models.User).filter(
        models.User.role == models.UserRole.COORDINADOR_GENERAL
    ).all()


@router.post(
    "/",
    response_model=schemas.UserResponseSchema,
    status_code=status.HTTP_201_CREATED,
)
def crear_coordinador(
    data: schemas.UserCreateSchema,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(require_coordinador_general),
):
    if db.query(models.User).filter(models.User.email == data.email).first():
        raise HTTPException(status_code=400, detail="El correo ya se encuentra registrado")

    nuevo_cg = models.User(
        email=data.email,
        hashed_password=get_password_hash(data.password),
        nombre=data.nombre,
        apellido=data.apellido,
        role=models.UserRole.COORDINADOR_GENERAL,
        is_active=True,
    )
    db.add(nuevo_cg)
    db.commit()
    db.refresh(nuevo_cg)
    return nuevo_cg


@router.patch("/{user_id}", response_model=schemas.UserResponseSchema)
def editar_coordinador(
    user_id: int,
    data: schemas.UserUpdateSchema,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(require_coordinador_general),
):
    cg = db.query(models.User).filter(
        models.User.id == user_id,
        models.User.role == models.UserRole.COORDINADOR_GENERAL,
    ).first()
    if not cg:
        raise HTTPException(status_code=404, detail="Coordinador General no encontrado")

    if data.email is not None and data.email != cg.email:
        email_in_use = db.query(models.User).filter(
            models.User.email == data.email,
            models.User.id != user_id,
        ).first()
        if email_in_use:
            raise HTTPException(status_code=400, detail="El correo ya se encuentra registrado")
        cg.email = data.email
    if data.nombre is not None:
        cg.nombre = data.nombre
    if data.apellido is not None:
        cg.apellido = data.apellido
    if data.activo is not None:
        if not data.activo:
            active_others = db.query(models.User).filter(
                models.User.role == models.UserRole.COORDINADOR_GENERAL,
                models.User.is_active.is_(True),
                models.User.id != user_id,
            ).count()
            if active_others == 0:
                raise HTTPException(
                    status_code=400,
                    detail="No se puede desactivar al único Coordinador General activo en el sistema.",
                )
        cg.is_active = data.activo

    db.commit()
    db.refresh(cg)
    return cg


@router.delete("/{user_id}")
def eliminar_coordinador(
    user_id: int,
    db: Session = Depends(database.get_db),
    admin: models.User = Depends(require_coordinador_general),
):
    cg = db.query(models.User).filter(
        models.User.id == user_id,
        models.User.role == models.UserRole.COORDINADOR_GENERAL,
    ).first()
    if not cg:
        raise HTTPException(status_code=404, detail="Coordinador General no encontrado")

    active_others = db.query(models.User).filter(
        models.User.role == models.UserRole.COORDINADOR_GENERAL,
        models.User.is_active.is_(True),
        models.User.id != user_id,
    ).count()
    if active_others == 0:
        raise HTTPException(
            status_code=400,
            detail="No se puede eliminar al único Coordinador General del sistema.",
        )

    db.delete(cg)
    db.commit()
    return {"message": f"Coordinador General con ID {user_id} eliminado exitosamente."}
