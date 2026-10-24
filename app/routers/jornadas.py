from datetime import datetime, UTC
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import database, dependencies, email_service, models, schemas
from app.dependencies import require_coordinador_general
from app.volunteer_notifications import obtener_voluntarios_notificables

router = APIRouter(
    prefix="/api/jornadas",
    tags=["Jornadas"],
)


def _combinar_fecha_hora(fecha: str, hora: str) -> datetime:
    try:
        return datetime.strptime(f"{fecha} {hora}", "%d/%m/%Y %H:%M")
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato inválido. Use la fecha DD/MM/YYYY y la hora HH:MM.",
        ) from error


def _validar_pasillero(db: Session, pasillero_id: int | None) -> models.Voluntario | None:
    if pasillero_id is None:
        return None
    voluntario = db.query(models.Voluntario).filter(
        models.Voluntario.id == pasillero_id,
        models.Voluntario.activo.is_(True),
        models.Voluntario.estatus_operativo == models.EstatusOperativo.ACTIVO,
    ).first()
    if not voluntario or voluntario.user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El CV asignado debe ser un voluntario activo con cuenta de acceso.",
        )
    usuario = db.query(models.User).filter(
        models.User.id == voluntario.user_id,
        models.User.is_active.is_(True),
        models.User.role == models.UserRole.VOLUNTARIO,
    ).first()
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La cuenta del CV debe estar activa y tener rol de voluntario.",
        )
    return voluntario


def _datos_alerta(jornada: models.Jornada, institucion: models.Institucion) -> dict[str, str | None]:
    pasillero = jornada.coordinador_visita
    return {
        "fecha": jornada.fecha_hora.strftime("%d/%m/%Y"),
        "hora": jornada.fecha_hora.strftime("%H:%M"),
        "institucion": institucion.nombre_lugar,
        "nombre_pasillero": (
            f"{pasillero.nombre} {pasillero.apellido}" if pasillero else "No asignado"
        ),
        "instrucciones": jornada.instrucciones_convocatoria,
    }


@router.post(
    "/",
    response_model=schemas.JornadaOut,
    status_code=status.HTTP_201_CREATED,
)
def crear_jornada(
    data: schemas.JornadaCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    fecha_hora = data.fecha_hora or _combinar_fecha_hora(data.fecha, data.hora)

    institucion = db.query(models.Institucion).filter(
        models.Institucion.id == data.lugar_id,
        models.Institucion.is_active.is_(True),
    ).first()
    if not institucion:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La institución no existe o está inactiva.",
        )

    _validar_pasillero(db, data.Pasillero_id)

    instrucciones = data.instrucciones if data.instrucciones is not None else data.instrucciones_convocatoria
    jornada = models.Jornada(
        fecha_hora=fecha_hora,
        lugar_id=data.lugar_id,
        Pasillero_id=data.Pasillero_id,
        estado=models.EstadoJornada.PROGRAMADA,
        instrucciones_convocatoria=instrucciones,
    )
    db.add(jornada)
    db.commit()
    db.refresh(jornada)

    destinatarios = [
        voluntario.email for voluntario in obtener_voluntarios_notificables(db)
    ]
    background_tasks.add_task(
        email_service.enviar_alerta_jornada,
        destinatarios=destinatarios,
        **_datos_alerta(jornada, institucion),
    )
    return jornada


@router.get("/", response_model=list[schemas.JornadaOut])
def listar_jornadas(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    return db.query(models.Jornada).order_by(models.Jornada.fecha_hora.desc()).all()


def _obtener_jornada_control(
    jornada_id: int,
    db: Session,
    current_user: models.User,
    *,
    permitir_cg: bool = True,
    exigir_activa: bool = False,
) -> models.Jornada:
    jornada = db.query(models.Jornada).filter(
        models.Jornada.id == jornada_id,
    ).first()
    if not jornada:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Jornada no encontrada.")

    es_cg = current_user.role == models.UserRole.COORDINADOR_GENERAL
    voluntario = db.query(models.Voluntario).filter(
        models.Voluntario.user_id == current_user.id,
        models.Voluntario.activo.is_(True),
        models.Voluntario.estatus_operativo == models.EstatusOperativo.ACTIVO,
    ).first()
    es_pasillero = (
        current_user.role == models.UserRole.VOLUNTARIO
        and voluntario is not None
        and jornada.Pasillero_id == voluntario.id
    )
    if not (es_pasillero or (permitir_cg and es_cg)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el pasillero asignado o un Coordinador General puede acceder a este control.",
        )
    if jornada.estado == models.EstadoJornada.CANCELADA:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede acceder al control de una jornada cancelada.",
        )
    if exigir_activa and jornada.estado not in (
        models.EstadoJornada.PROGRAMADA,
        models.EstadoJornada.POSPUESTA,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La jornada ya no está activa para editar el informe.",
        )
    return jornada


@router.get("/mis-asignaciones", response_model=list[schemas.JornadaPasilleroOut])
def listar_asignaciones_pasillero(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    if current_user.role != models.UserRole.VOLUNTARIO:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta vista está disponible únicamente para voluntarios pasilleros.",
        )

    voluntario = db.query(models.Voluntario).filter(
        models.Voluntario.user_id == current_user.id,
        models.Voluntario.activo.is_(True),
        models.Voluntario.estatus_operativo == models.EstatusOperativo.ACTIVO,
    ).first()
    if not voluntario:
        return []

    jornadas = db.query(
        models.Jornada,
        models.Institucion.nombre_lugar,
    ).join(
        models.Institucion,
        models.Institucion.id == models.Jornada.lugar_id,
    ).filter(
        models.Jornada.Pasillero_id == voluntario.id,
        models.Jornada.estado.in_(
            (models.EstadoJornada.PROGRAMADA, models.EstadoJornada.POSPUESTA)
        ),
    ).order_by(models.Jornada.fecha_hora.asc()).all()
    return [
        {
            "id": jornada.id,
            "fecha_hora": jornada.fecha_hora,
            "estado": jornada.estado,
            "nombre_institucion": nombre_institucion,
        }
        for jornada, nombre_institucion in jornadas
    ]


@router.get("/{jornada_id}/control", response_model=schemas.JornadaControlOut)
def obtener_control_pasillero(
    jornada_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    jornada = _obtener_jornada_control(jornada_id, db, current_user)
    institucion = db.query(models.Institucion).filter(
        models.Institucion.id == jornada.lugar_id,
    ).first()
    asistencias = db.query(
        models.Voluntario,
        models.JornadaAsistencia.asistencia_reportada,
    ).join(
        models.JornadaAsistencia,
        models.JornadaAsistencia.voluntario_id == models.Voluntario.id,
    ).filter(
        models.JornadaAsistencia.jornada_id == jornada.id,
        models.JornadaAsistencia.asistio.is_(True),
    ).order_by(
        models.Voluntario.apellido,
        models.Voluntario.nombre,
    ).all()
    return {
        "id": jornada.id,
        "fecha_hora": jornada.fecha_hora,
        "estado": jornada.estado,
        "nombre_institucion": institucion.nombre_lugar if institucion else "Sin institución",
        "pacientes_ninos": jornada.pacientes_ninos,
        "pacientes_adultos": jornada.pacientes_adultos,
        "acompanantes": jornada.acompanantes,
        "personal_medico": jornada.personal_medico,
        "personal_apoyo": jornada.personal_apoyo,
        "pisos_visitados": jornada.pisos_visitados,
        "emergencia_registrada": jornada.emergencia_registrada,
        "observaciones": jornada.observaciones,
        "voluntarios_confirmados": [
            {
                "voluntario_id": voluntario.id,
                "nombre": voluntario.nombre,
                "apellido": voluntario.apellido,
                "cedula": voluntario.cedula,
                "stage_name": voluntario.stage_name,
                "asistencia_reportada": asistencia_reportada,
            }
            for voluntario, asistencia_reportada in asistencias
        ],
    }


@router.patch("/{jornada_id}/informe", response_model=schemas.JornadaControlOut)
def actualizar_informe_pasillero(
    jornada_id: int,
    informe: schemas.JornadaInformeUpdate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    jornada = _obtener_jornada_control(
        jornada_id,
        db,
        current_user,
        exigir_activa=True,
    )
    cambios = informe.model_dump(exclude_unset=True)
    if not cambios:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Indique al menos un dato para guardar.",
        )
    metricas = {
        "pacientes_ninos",
        "pacientes_adultos",
        "acompanantes",
        "personal_medico",
        "personal_apoyo",
    }
    asistencia_voluntarios = cambios.pop("asistencia_voluntarios", None)
    if asistencia_voluntarios is not None:
        ids_voluntarios = [item["voluntario_id"] for item in asistencia_voluntarios]
        if len(ids_voluntarios) != len(set(ids_voluntarios)):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="No repita voluntarios en el registro de asistencia.",
            )
        asistencias = db.query(models.JornadaAsistencia).filter(
            models.JornadaAsistencia.jornada_id == jornada.id,
            models.JornadaAsistencia.voluntario_id.in_(ids_voluntarios),
            models.JornadaAsistencia.asistio.is_(True),
        ).all() if ids_voluntarios else []
        if len(asistencias) != len(ids_voluntarios):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="La lista incluye voluntarios que no confirmaron esta jornada.",
            )
        asistencia_por_voluntario = {
            asistencia.voluntario_id: asistencia for asistencia in asistencias
        }
        for item in asistencia_voluntarios:
            asistencia_por_voluntario[item["voluntario_id"]].asistencia_reportada = item[
                "asistio"
            ]
    if any(cambios[campo] is None for campo in metricas.intersection(cambios)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Las métricas numéricas no pueden ser nulas.",
        )
    for campo, valor in cambios.items():
        setattr(jornada, campo, valor.strip() or None if isinstance(valor, str) else valor)
    jornada.estado = models.EstadoJornada.COMPLETADA
    db.commit()
    db.refresh(jornada)
    return obtener_control_pasillero(jornada_id, db, current_user)


@router.get("/activas", response_model=list[schemas.JornadaConvocatoriaOut])
def listar_convocatorias_activas(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    if current_user.role != models.UserRole.VOLUNTARIO:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo los voluntarios pueden consultar sus convocatorias.",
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

    convocatorias = db.query(
        models.Jornada,
        models.Institucion.nombre_lugar,
        models.Voluntario.nombre,
        models.Voluntario.apellido,
        models.JornadaAsistencia.id,
        models.JornadaAsistencia.asistio,
    ).join(
        models.Institucion,
        models.Institucion.id == models.Jornada.lugar_id,
    ).outerjoin(
        models.Voluntario,
        models.Voluntario.id == models.Jornada.Pasillero_id,
    ).outerjoin(
        models.JornadaAsistencia,
        and_(
            models.JornadaAsistencia.jornada_id == models.Jornada.id,
            models.JornadaAsistencia.voluntario_id == voluntario.id,
        ),
    ).filter(
        models.Jornada.estado.in_(
            (models.EstadoJornada.PROGRAMADA, models.EstadoJornada.POSPUESTA)
        ),
        models.Jornada.fecha_hora >= datetime.now(),
    ).order_by(models.Jornada.fecha_hora.asc()).all()

    return [
        {
            "id": jornada.id,
            "fecha_hora": jornada.fecha_hora,
            "estado": jornada.estado,
            "nombre_institucion": nombre_institucion,
            "nombre_pasillero": (
                f"{nombre_pasillero} {apellido_pasillero}"
                if nombre_pasillero
                else None
            ),
            "instrucciones": jornada.instrucciones_convocatoria,
            "confirmada": asistencia_id is not None and asistio is True,
            "rechazada": asistencia_id is not None and asistio is False,
        }
        for (
            jornada,
            nombre_institucion,
            nombre_pasillero,
            apellido_pasillero,
            asistencia_id,
            asistio,
        ) in convocatorias
    ]


def _responder_asistencia(
    jornada_id: int,
    confirmar: bool,
    db: Session,
    current_user: models.User,
):
    jornada = db.query(models.Jornada).filter(models.Jornada.id == jornada_id).first()
    if not jornada:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Jornada no encontrada.",
        )
    if current_user.role != models.UserRole.VOLUNTARIO:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo los voluntarios pueden confirmar asistencia.",
        )
    if jornada.fecha_hora < datetime.now():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="La fecha y hora de la jornada ya pasó; no se puede responder a esta convocatoria.",
        )
    if jornada.estado not in (
        models.EstadoJornada.PROGRAMADA,
        models.EstadoJornada.POSPUESTA,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La jornada no está activa para confirmar asistencia.",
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

    asistencia = db.query(models.JornadaAsistencia).filter(
        models.JornadaAsistencia.jornada_id == jornada_id,
        models.JornadaAsistencia.voluntario_id == voluntario.id,
    ).first()
    respuesta_ya_registrada = (
        asistencia is not None and asistencia.asistio is confirmar
    )
    if asistencia is None:
        asistencia = models.JornadaAsistencia(
            jornada_id=jornada_id,
            user_id=current_user.id,
            voluntario_id=voluntario.id,
            asistio=confirmar,
        )
        db.add(asistencia)
    else:
        asistencia.asistio = confirmar

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        asistencia = db.query(models.JornadaAsistencia).filter(
            models.JornadaAsistencia.jornada_id == jornada_id,
            models.JornadaAsistencia.voluntario_id == voluntario.id,
        ).first()
        if asistencia:
            respuesta_ya_registrada = asistencia.asistio is confirmar
            asistencia.asistio = confirmar
            db.commit()
        else:
            raise

    return {
        "message": (
            "La asistencia ya estaba confirmada."
            if confirmar and respuesta_ya_registrada
            else "Asistencia confirmada exitosamente."
            if confirmar
            else "Ya habías rechazado esta convocatoria."
            if respuesta_ya_registrada
            else "Has rechazado esta convocatoria."
        ),
        "confirmada": confirmar,
        "rechazada": not confirmar,
    }


@router.post("/{jornada_id}/asistencia", status_code=status.HTTP_200_OK)
def registrar_asistencia(
    jornada_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    return _responder_asistencia(jornada_id, True, db, current_user)


@router.post("/{jornada_id}/rechazar", status_code=status.HTTP_200_OK)
def rechazar_asistencia(
    jornada_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    return _responder_asistencia(jornada_id, False, db, current_user)


@router.patch("/{jornada_id}", response_model=schemas.JornadaOut)
def actualizar_jornada(
    jornada_id: int,
    data: schemas.JornadaUpdate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    jornada = db.query(models.Jornada).filter(models.Jornada.id == jornada_id).first()
    if not jornada:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Jornada no encontrada.")
    if jornada.estado not in (
        models.EstadoJornada.PROGRAMADA,
        models.EstadoJornada.POSPUESTA,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Solo se pueden actualizar jornadas programadas o pospuestas.",
        )

    cambios = data.model_dump(exclude_unset=True)
    if not cambios:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No se indicaron cambios.")
    if "estado" in cambios and cambios["estado"] not in (
        models.EstadoJornada.PROGRAMADA,
        models.EstadoJornada.POSPUESTA,
        models.EstadoJornada.CANCELADA,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Este endpoint solo permite programar, posponer o cancelar jornadas.",
        )

    if data.fecha_hora is not None:
        jornada.fecha_hora = data.fecha_hora
    elif data.fecha is not None and data.hora is not None:
        jornada.fecha_hora = _combinar_fecha_hora(data.fecha, data.hora)

    institucion = None
    if data.lugar_id is not None:
        institucion = db.query(models.Institucion).filter(
            models.Institucion.id == data.lugar_id,
            models.Institucion.is_active.is_(True),
        ).first()
        if not institucion:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="La institución no existe o está inactiva.")
        jornada.lugar_id = data.lugar_id

    if "Pasillero_id" in cambios:
        _validar_pasillero(db, data.Pasillero_id)
        jornada.Pasillero_id = data.Pasillero_id
    if "instrucciones" in cambios or "instrucciones_convocatoria" in cambios:
        jornada.instrucciones_convocatoria = (
            data.instrucciones
            if data.instrucciones is not None
            else data.instrucciones_convocatoria
        )
    if data.estado is not None:
        jornada.estado = data.estado

    db.commit()
    db.refresh(jornada)
    if institucion is None:
        institucion = db.query(models.Institucion).filter(
            models.Institucion.id == jornada.lugar_id,
        ).first()
    destinatarios = [
        voluntario.email
        for voluntario in obtener_voluntarios_notificables(db, jornada_id)
    ]
    if destinatarios and institucion:
        background_tasks.add_task(
            email_service.enviar_alerta_jornada,
            destinatarios=destinatarios,
            **_datos_alerta(jornada, institucion),
            cambio=True,
            cancelada=jornada.estado == models.EstadoJornada.CANCELADA,
        )
    return jornada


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


@router.delete("/{jornada_id}")
def eliminar_jornada(
    jornada_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    jornada = db.query(models.Jornada).filter(
        models.Jornada.id == jornada_id,
    ).first()
    if not jornada:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Jornada no encontrada.",
        )
    db.delete(jornada)
    db.commit()
    return {"message": f"Jornada {jornada_id} eliminada correctamente."}