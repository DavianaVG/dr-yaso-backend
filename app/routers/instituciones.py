from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import database, models, schemas
from app.dependencies import require_coordinador_general

router = APIRouter(
    prefix="/api/instituciones",
    tags=["Catálogo de Instituciones"],
)


@router.post(
    "/",
    response_model=schemas.InstitucionOut,
    status_code=status.HTTP_201_CREATED,
)
def crear_institucion(
    data: schemas.InstitucionCreate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    existente = db.query(models.Institucion).filter(
        models.Institucion.nombre_lugar.ilike(data.nombre_lugar)
    ).first()
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una institución con ese nombre.",
        )

    institucion = models.Institucion(**data.model_dump())
    db.add(institucion)
    try:
        db.commit()
        db.refresh(institucion)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una institución con ese nombre.",
        )
    return institucion


@router.get("/", response_model=list[schemas.InstitucionOut])
def listar_instituciones(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    return db.query(models.Institucion).order_by(models.Institucion.nombre_lugar).all()


@router.delete("/{institucion_id}")
def eliminar_institucion(
    institucion_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    institucion = db.query(models.Institucion).filter(
        models.Institucion.id == institucion_id
    ).first()
    if not institucion:
        raise HTTPException(status_code=404, detail="Institución no encontrada.")

    tiene_jornadas = db.query(models.Jornada.id).filter(
        models.Jornada.lugar_id == institucion_id
    ).first()
    if tiene_jornadas:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede eliminar una institución asociada a jornadas.",
        )

    db.delete(institucion)
    db.commit()
    return {"mensaje": "Institución eliminada correctamente."}
