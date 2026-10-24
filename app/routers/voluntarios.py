from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import extract
from sqlalchemy.orm import Session

from app import database, models, dependencies, schemas
from app.volunteer_history import obtener_historial_voluntario, obtener_voluntario_activo


router = APIRouter(
    prefix="/api/voluntarios",
    tags=["Voluntarios"],
)
historial_router = APIRouter(
    prefix="/api/voluntario",
    tags=["Voluntarios"],
)


def _obtener_perfil_voluntario(
    db: Session,
    current_user: models.User,
) -> models.Voluntario:
    return obtener_voluntario_activo(db, current_user)


@router.get("/me", response_model=schemas.VoluntarioPerfilOut)
def obtener_mi_perfil(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    return _obtener_perfil_voluntario(db, current_user)


@historial_router.get(
    "/historial",
    response_model=list[schemas.VoluntarioHistorialOut],
)
def obtener_mi_historial(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    return obtener_historial_voluntario(db, current_user)


@router.get("/{voluntario_id}/jornadas", response_model=list[schemas.JornadaOut])
def obtener_jornadas_voluntario(
    voluntario_id: int,
    mes: int | None = None,
    anio: int | None = None,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    if current_user.role != models.UserRole.COORDINADOR_GENERAL:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo un Coordinador General puede consultar el historial operativo de jornadas.",
        )

    # 1. Validar parámetros obligatorios
    if mes is None or anio is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Se requieren los parámetros mes y anio.",
        )

    # 2. Validar si el voluntario existe
    voluntario = db.query(models.Voluntario).filter(models.Voluntario.id == voluntario_id).first()
    if not voluntario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Voluntario no encontrado.",
        )

    return (
        db.query(models.Jornada)
        .filter(
            models.Jornada.Pasillero_id == voluntario_id,
            extract("month", models.Jornada.fecha_hora) == mes,
            extract("year", models.Jornada.fecha_hora) == anio,
        )
        .all()
    )