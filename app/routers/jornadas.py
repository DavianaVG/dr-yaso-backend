from datetime import datetime, UTC
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import database, dependencies, models, schemas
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
    # 1. Convertir fecha (DD/MM/YYYY) y hora (HH:MM) al formato datetime requerido por la base de datos
    try:
        fecha_hora_str = f"{data.fecha} {data.hora}"
        parsed_fecha_hora = datetime.strptime(fecha_hora_str, "%d/%m/%Y %H:%M")
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato inválido. Use la fecha en formato DD/MM/YYYY y la hora en formato HH:MM (ej. 25/10/2026 14:30)."
        )

    # 2. Validar que la institución exista y esté activa
    institucion = db.query(models.Institucion).filter(
        models.Institucion.id == data.lugar_id,
        models.Institucion.is_active.is_(True),
    ).first()
    if not institucion:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La institución no existe o está inactiva.",
        )
        
    # 3. Validar que el CV asignado sea un voluntario activo con cuenta de acceso
    coordinador = db.query(models.Voluntario).filter(
        models.Voluntario.id == data.Pasillero_id,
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

    # 4. Crear la jornada excluyendo los campos separados e inyectando el datetime combinado
    jornada_data = data.model_dump(exclude={"fecha", "hora"})
    jornada = models.Jornada(
        **jornada_data,
        fecha_hora=parsed_fecha_hora
    )
    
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


@router.post("/{jornada_id}/asistencia", status_code=status.HTTP_200_OK)
def registrar_asistencia(
    jornada_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    jornada = db.query(models.Jornada).filter(models.Jornada.id == jornada_id).first()
    if not jornada:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Jornada no encontrada.",
        )
    
    return {"message": "Asistencia registrada exitosamente"}


@router.post("/{jornada_id}/cerrar", response_model=schemas.JornadaOut)
def cerrar_jornada(
    jornada_id: int,
    cierre: schemas.CierreJornadaSchema,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    jornada = db.query(models.Jornada).filter(models.Jornada.id == jornada_id).first()
    if not jornada:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Jornada no encontrada.",
        )

    jornada.estado = models.EstadoJornada.COMPLETADA
    jornada.beneficiarios_directos = cierre.beneficiarios_directos
    jornada.beneficiarios_indirectos = cierre.beneficiarios_indirectos
    jornada.observaciones_cierre = cierre.observaciones_cierre
    jornada.cerrada_el = datetime.now(UTC)
    db.commit()
    db.refresh(jornada)
    return jornada