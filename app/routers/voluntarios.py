from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import extract
from sqlalchemy.orm import Session

from app import database, models, dependencies, schemas


router = APIRouter(
    prefix="/api/voluntarios",
    tags=["Voluntarios"],
)

@router.get("/{voluntario_id}/jornadas", response_model=list[schemas.JornadaOut])
def obtener_jornadas_voluntario(
    voluntario_id: int,
    mes: int | None = None,
    anio: int | None = None,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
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

    # 3. Validar permisos de acceso ( Ownership / Coordinador General )
    es_coordinador_general = current_user.rol in [
        models.UserRole.COORDINADOR_GENERAL,
        "coordinador_general",
    ]
    
    # Compara contra el user_id vinculado al voluntario o el id del voluntario según corresponda en tus modelos
    es_dueno = (
        current_user.id == voluntario.user_id 
        if hasattr(voluntario, "user_id") and voluntario.user_id 
        else current_user.id == voluntario_id
    )

    if not es_coordinador_general and not es_dueno:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para consultar las jornadas de otro voluntario.",
        )

    # 4. Retornar las jornadas del voluntario
    return (
        db.query(models.Jornada)
        .filter(
            models.Jornada.coordinador_visita_id == voluntario_id,
            extract("month", models.Jornada.fecha_hora) == mes,
            extract("year", models.Jornada.fecha_hora) == anio,
        )
        .all()
    )