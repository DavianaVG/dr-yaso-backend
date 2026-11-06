from email_validator import EmailNotValidError, validate_email
from sqlalchemy.orm import Session

from app import models


def email_apto_para_notificacion(email: str) -> bool:
    if "@example.com" in email.casefold():
        return False
    try:
        validate_email(email, check_deliverability=False)
    except EmailNotValidError:
        return False
    return True


def obtener_voluntarios_notificables(
    db: Session,
    jornada_id: int | None = None,
) -> list[models.Voluntario]:
    query = db.query(models.Voluntario).filter(
        models.Voluntario.activo.is_(True),
        models.Voluntario.estatus_operativo == models.EstatusOperativo.ACTIVO,
    )
    if jornada_id is not None:
        query = query.join(
            models.JornadaAsistencia,
            models.JornadaAsistencia.voluntario_id == models.Voluntario.id,
        ).filter(
            models.JornadaAsistencia.jornada_id == jornada_id,
            models.JornadaAsistencia.asistio.is_(True),
        )

    return [
        voluntario
        for voluntario in query.distinct().all()
        if email_apto_para_notificacion(voluntario.email)
    ]
