from datetime import datetime
from typing import TypedDict

from fastapi import HTTPException, status
from sqlalchemy import and_, exists, or_
from sqlalchemy.orm import Session

from app import models


class HistorialVoluntarioRecord(TypedDict):
    jornada_id: int
    fecha_hora: datetime
    institucion: str
    rol: str
    estatus: models.EstadoJornada


def obtener_voluntario_activo(
    db: Session,
    current_user: models.User,
) -> models.Voluntario:
    if current_user.role != models.UserRole.VOLUNTARIO:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El perfil personal está disponible únicamente para voluntarios.",
        )
    voluntario = db.query(models.Voluntario).filter(
        models.Voluntario.user_id == current_user.id,
        models.Voluntario.activo.is_(True),
        models.Voluntario.estatus_operativo == models.EstatusOperativo.ACTIVO,
    ).first()
    if not voluntario:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La cuenta no está vinculada a un voluntario activo.",
        )
    return voluntario


def obtener_historial_voluntario(
    db: Session,
    current_user: models.User,
) -> list[HistorialVoluntarioRecord]:
    voluntario = obtener_voluntario_activo(db, current_user)
    asistencia_reportada = exists().where(
        and_(
            models.JornadaAsistencia.jornada_id == models.Jornada.id,
            or_(
                models.JornadaAsistencia.user_id == current_user.id,
                models.JornadaAsistencia.voluntario_id == voluntario.id,
            ),
            models.JornadaAsistencia.asistio.is_(True),
            models.JornadaAsistencia.asistencia_reportada.is_(True),
        )
    )
    registros = (
        db.query(
            models.Jornada.id,
            models.Jornada.fecha_hora,
            models.Institucion.nombre_lugar,
            models.Jornada.Pasillero_id,
            models.Jornada.estado,
        )
        .join(
            models.Institucion,
            models.Institucion.id == models.Jornada.lugar_id,
        )
        .outerjoin(
            models.Voluntario,
            models.Voluntario.id == models.Jornada.Pasillero_id,
        )
        .filter(
            models.Jornada.estado == models.EstadoJornada.COMPLETADA,
            or_(
                asistencia_reportada,
                models.Jornada.Pasillero_id == voluntario.id,
            ),
        )
        .order_by(models.Jornada.fecha_hora.desc())
        .all()
    )
    return [
        {
            "jornada_id": jornada_id,
            "fecha_hora": fecha_hora,
            "institucion": institucion,
            "rol": "Pasillero" if pasillero_id == voluntario.id else "Voluntario",
            "estatus": estatus,
        }
        for (
            jornada_id,
            fecha_hora,
            institucion,
            pasillero_id,
            estatus,
        ) in registros
    ]
