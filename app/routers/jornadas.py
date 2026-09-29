from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import database, models, schemas
from app.dependencies import require_coordinador_general

router = APIRouter(
    prefix="/api/jornadas",
    tags=["Jornadas"],
)


@router.post(
    "/",
    response_model=schemas.JornadaOut,
    status_code=status.HTTP_201_CREATED,
)
def crear_jornada(
    data: schemas.JornadaCreate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    institucion = db.query(models.Institucion).filter(
        models.Institucion.id == data.lugar_id,
        models.Institucion.is_active.is_(True),
    ).first()
    if not institucion:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La institución no existe o está inactiva.",
        )

    coordinador = db.query(models.Voluntario).filter(
        models.Voluntario.id == data.coordinador_visita_id,
        models.Voluntario.activo.is_(True),
    ).first()
    if not coordinador or coordinador.user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El CV asignado debe ser un voluntario activo con cuenta de acceso.",
        )

    usuario_cv = db.query(models.User).filter(
        models.User.id == coordinador.user_id,
        models.User.is_active.is_(True),
        models.User.role == models.UserRole.VOLUNTARIO,
    ).first()
    if not usuario_cv:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La cuenta del CV debe estar activa y tener rol de voluntario.",
        )

    jornada = models.Jornada(**data.model_dump())
    db.add(jornada)
    db.commit()
    db.refresh(jornada)
    return jornada


@router.get("/", response_model=list[schemas.JornadaOut])
def listar_jornadas(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    return db.query(models.Jornada).order_by(models.Jornada.fecha_hora.desc()).all()
