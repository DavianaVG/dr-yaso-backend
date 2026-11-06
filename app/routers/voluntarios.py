from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import and_, exists, extract, or_
from sqlalchemy.orm import Session

from app import database, dependencies, models, schemas
from app.volunteer_history import (
    obtener_historial_voluntario,
    obtener_voluntario_activo,
)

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


@router.get("/activos", response_model=list[schemas.VoluntarioResponse])
def listar_voluntarios_activos(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general),
):
    return (
        db.query(models.Voluntario)
        .join(models.User, models.User.id == models.Voluntario.user_id)
        .filter(
            models.Voluntario.activo.is_(True),
            models.Voluntario.estatus_operativo == models.EstatusOperativo.ACTIVO,
            models.User.is_active.is_(True),
            models.User.role.in_(
                (
                    models.UserRole.VOLUNTARIO,
                    models.UserRole.COORDINADOR_GENERAL,
                )
            ),
        )
        .order_by(models.Voluntario.nombre, models.Voluntario.apellido)
        .all()
    )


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


@router.get("/{voluntario_id}/estadisticas")
def obtener_estadisticas_voluntario(
    voluntario_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    if current_user.role != models.UserRole.COORDINADOR_GENERAL:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo un Coordinador General puede consultar el historial operativo de jornadas.",
        )

    voluntario = db.query(models.Voluntario).filter(
        models.Voluntario.id == voluntario_id
    ).first()
    if not voluntario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Voluntario no encontrado.",
        )

    asistencia_confirmada = exists().where(
        and_(
            models.JornadaAsistencia.jornada_id == models.Jornada.id,
            or_(
                models.JornadaAsistencia.voluntario_id == voluntario.id,
                models.JornadaAsistencia.user_id == voluntario.user_id,
            ),
            models.JornadaAsistencia.asistio.is_(True),
            models.JornadaAsistencia.asistencia_reportada.is_(True),
        )
    )
    jornadas = db.query(
        models.Jornada.fecha_hora,
        models.Jornada.Pasillero_id,
        models.Jornada.Pasillero_coordinador_id,
    ).filter(
        models.Jornada.estado == models.EstadoJornada.COMPLETADA,
        or_(
            models.Jornada.Pasillero_id == voluntario.id,
            models.Jornada.Pasillero_coordinador_id == voluntario.user_id,
            asistencia_confirmada,
        ),
    ).order_by(models.Jornada.fecha_hora.desc()).all()

    return {
        "visitas": [
            {
                "fecha_hora": fecha_hora,
                "rol": (
                    "Pasillero"
                    if pasillero_id == voluntario.id
                    or pasillero_coordinador_id == voluntario.user_id
                    else "Voluntario"
                ),
            }
            for fecha_hora, pasillero_id, pasillero_coordinador_id in jornadas
        ]
    }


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
            or_(
                models.Jornada.Pasillero_id == voluntario_id,
                models.Jornada.Pasillero_coordinador_id == voluntario.user_id,
            ),
            extract("month", models.Jornada.fecha_hora) == mes,
            extract("year", models.Jornada.fecha_hora) == anio,
        )
        .all()
    )