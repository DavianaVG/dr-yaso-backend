from datetime import datetime, UTC
from io import BytesIO
from pathlib import Path
import unicodedata
import zipfile

import pandas as pd
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import database, dependencies, email_service, models, schemas
from app.dependencies import require_coordinador_general
from app.volunteer_notifications import obtener_voluntarios_notificables

router = APIRouter(
    prefix="/api/jornadas",
    tags=["Jornadas"],
)
MAX_IMPORT_BYTES = 10 * 1024 * 1024
MAX_IMPORT_ROWS = 2000


def _combinar_fecha_hora(fecha: str, hora: str) -> datetime:
    try:
        return datetime.strptime(f"{fecha} {hora}", "%d/%m/%Y %H:%M")
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato inválido. Use la fecha DD/MM/YYYY y la hora HH:MM.",
        ) from error


def _validar_fecha_jornada_futura(fecha_hora: datetime) -> None:
    if fecha_hora.tzinfo is not None:
        fecha_hora = fecha_hora.astimezone().replace(tzinfo=None)
    if fecha_hora <= datetime.now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La fecha y hora de la jornada deben ser futuras.",
        )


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
            detail="El pasillero asignado debe ser un voluntario activo con cuenta de acceso.",
        )
    usuario = db.query(models.User).filter(
        models.User.id == voluntario.user_id,
        models.User.is_active.is_(True),
        models.User.role.in_(
            (
                models.UserRole.VOLUNTARIO,
                models.UserRole.COORDINADOR_GENERAL,
            )
        ),
    ).first()
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La cuenta del pasillero debe estar activa y tener rol de voluntario.",
        )
    return voluntario


def _nombre_coordinador(coordinador: models.User) -> tuple[str, str]:
    perfil_voluntario = coordinador.voluntario
    nombre = (
        coordinador.nombre
        or (perfil_voluntario.nombre if perfil_voluntario else None)
        or coordinador.email
    )
    apellido = coordinador.apellido or (
        perfil_voluntario.apellido if perfil_voluntario else ""
    )
    return nombre, apellido


def _resolver_pasillero(
    db: Session,
    pasillero_id: int | None,
    coordinador_id: int | None,
) -> tuple[models.Voluntario | None, models.User | None]:
    if pasillero_id is not None and coordinador_id is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Indique un único pasillero.",
        )
    if coordinador_id is not None:
        coordinador = db.query(models.User).filter(
            models.User.id == coordinador_id,
            models.User.is_active.is_(True),
            models.User.role == models.UserRole.COORDINADOR_GENERAL,
        ).first()
        if not coordinador:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El Coordinador General no existe o está inactivo.",
            )
        return None, coordinador
    return _validar_pasillero(db, pasillero_id), None


def _datos_alerta(jornada: models.Jornada, institucion: models.Institucion) -> dict[str, str | None]:
    pasillero_nombre = jornada.pasillero_nombre
    if jornada.coordinador_visita:
        pasillero_nombre = (
            f"{jornada.coordinador_visita.nombre} "
            f"{jornada.coordinador_visita.apellido}"
        )
    elif jornada.coordinador_pasillero:
        nombre, apellido = _nombre_coordinador(jornada.coordinador_pasillero)
        pasillero_nombre = f"{nombre} {apellido}".strip()
    return {
        "fecha": jornada.fecha_hora.strftime("%d/%m/%Y"),
        "hora": jornada.fecha_hora.strftime("%H:%M"),
        "institucion": institucion.nombre_lugar,
        "nombre_pasillero": pasillero_nombre or "No asignado",
        "instrucciones": jornada.instrucciones_convocatoria,
    }


def _normalizar_columna(nombre: object) -> str:
    texto = unicodedata.normalize("NFKD", str(nombre))
    sin_acentos = "".join(caracter for caracter in texto if not unicodedata.combining(caracter))
    return "".join(caracter for caracter in sin_acentos.lower() if caracter.isalnum())


def _normalizar_nombre_persona(nombre: str) -> str:
    texto = unicodedata.normalize("NFKD", nombre)
    sin_acentos = "".join(
        caracter for caracter in texto if not unicodedata.combining(caracter)
    )
    return " ".join(sin_acentos.casefold().split())


def _indexar_voluntarios_por_nombre(
    db: Session,
) -> dict[str, list[models.Voluntario]]:
    voluntarios_por_nombre: dict[str, list[models.Voluntario]] = {}
    for voluntario in db.query(models.Voluntario).all():
        nombre_completo = f"{voluntario.nombre} {voluntario.apellido}"
        clave = _normalizar_nombre_persona(nombre_completo)
        voluntarios_por_nombre.setdefault(clave, []).append(voluntario)
    return voluntarios_por_nombre


def _resolver_asistentes_historicos(
    asistentes: list[tuple[str, str]],
    voluntarios_por_nombre: dict[str, list[models.Voluntario]],
) -> tuple[list[models.JornadaAsistente], list[models.Voluntario]]:
    asistentes_historicos = []
    voluntarios_asistentes: dict[int, models.Voluntario] = {}
    nombres_registrados: set[str] = set()

    for nombre, apellido in asistentes:
        clave = _normalizar_nombre_persona(f"{nombre} {apellido}")
        if not clave or clave in nombres_registrados:
            continue
        nombres_registrados.add(clave)

        coincidencias = voluntarios_por_nombre.get(clave, [])
        if len(coincidencias) > 1:
            raise ValueError(
                f"El asistente {nombre} {apellido} coincide con varios voluntarios; "
                "revise el nombre para evitar asignar la asistencia incorrectamente."
            )
        if not coincidencias:
            asistentes_historicos.append(
                models.JornadaAsistente(
                    nombre=nombre.strip(),
                    apellido=apellido.strip(),
                )
            )
            continue
        voluntario = coincidencias[0]
        if voluntario.user_id is None:
            raise ValueError(
                f"El voluntario {nombre} {apellido} no tiene una cuenta vinculada "
                "para registrar su asistencia en el historial personal."
            )
        voluntarios_asistentes[voluntario.id] = voluntario
        asistentes_historicos.append(
            models.JornadaAsistente(
                nombre=voluntario.nombre,
                apellido=voluntario.apellido,
            )
        )

    return asistentes_historicos, list(voluntarios_asistentes.values())


def _valor_vacio(valor: object) -> bool:
    return valor is None or bool(pd.isna(valor)) or not str(valor).strip()


def _leer_entero_importado(
    fila: pd.Series,
    columnas: dict[str, str],
    *nombres: str,
    predeterminado: int | None = 0,
) -> int | None:
    columna = next((columnas[nombre] for nombre in nombres if nombre in columnas), None)
    if columna is None or _valor_vacio(fila[columna]):
        return predeterminado
    valor = float(fila[columna])
    if not valor.is_integer() or valor < 0:
        raise ValueError(f"El valor de {columna} debe ser un entero no negativo.")
    return int(valor)


def _obtener_fecha_hora(fila: pd.Series, columnas: dict[str, str]) -> datetime:
    campo_fecha = (
        columnas.get("fechahora")
        or columnas.get("fechayhora")
        or columnas.get("dateandtime")
        or columnas.get("datetime")
    )
    if campo_fecha:
        fecha_hora = pd.to_datetime(fila[campo_fecha], dayfirst=True, errors="coerce")
    else:
        campo_fecha = columnas.get("fecha") or columnas.get("date")
        campo_hora = columnas.get("hora") or columnas.get("time")
        fecha = fila[campo_fecha]
        hora = fila[campo_hora]
        fecha_hora = pd.to_datetime(
            f"{fecha} {hora}",
            dayfirst=True,
            errors="coerce",
        )
    if pd.isna(fecha_hora):
        raise ValueError("Fecha u hora no válida.")
    return fecha_hora.to_pydatetime()


@router.post("/importar")
async def importar_jornadas(
    background_tasks: BackgroundTasks,
    archivo: UploadFile = File(...),
    pasillero_obligatorio: bool = Form(False),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    extension = Path(archivo.filename or "").suffix.lower()
    if extension not in {".xlsx", ".csv"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo debe tener formato .xlsx o .csv.",
        )

    contenido = await archivo.read(MAX_IMPORT_BYTES + 1)
    if len(contenido) > MAX_IMPORT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="El archivo no puede superar 10 MB.",
        )

    try:
        dataframe = (
            pd.read_excel(BytesIO(contenido), dtype=object)
            if extension == ".xlsx"
            else pd.read_csv(BytesIO(contenido), dtype=object, encoding="utf-8-sig")
        )
    except (
        ValueError,
        UnicodeDecodeError,
        zipfile.BadZipFile,
        pd.errors.ParserError,
        pd.errors.EmptyDataError,
    ) as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se pudo leer el archivo. Verifica que sea un Excel o CSV válido.",
        ) from error

    columnas = {_normalizar_columna(nombre): nombre for nombre in dataframe.columns}
    columna_institucion = columnas.get("institucion") or columnas.get("institution")
    if columna_institucion is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Falta la columna obligatoria Institución.",
        )
    tiene_fecha_compuesta = any(
        nombre in columnas
        for nombre in ("fechahora", "fechayhora", "dateandtime", "datetime")
    )
    tiene_fecha_y_hora = (
        ("fecha" in columnas or "date" in columnas)
        and ("hora" in columnas or "time" in columnas)
    )
    if not tiene_fecha_compuesta and not tiene_fecha_y_hora:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incluye Fecha y Hora, o una columna Fecha y hora.",
        )
    if len(dataframe) > MAX_IMPORT_ROWS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"El archivo no puede contener más de {MAX_IMPORT_ROWS} filas.",
        )
    columna_pasillero = columnas.get("pasillero") or columnas.get("lead")
    if pasillero_obligatorio and columna_pasillero is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Falta la columna obligatoria Pasillero.",
        )

    instituciones: dict[str, list[models.Institucion]] = {}
    for institucion in db.query(models.Institucion).filter(
        models.Institucion.is_active.is_(True)
    ).all():
        instituciones.setdefault(institucion.nombre_lugar.strip().casefold(), []).append(institucion)

    pasilleros: dict[str, list[tuple[str, models.Voluntario | models.User]]] = {}
    voluntarios = db.query(models.Voluntario).join(
        models.User,
        models.User.id == models.Voluntario.user_id,
    ).filter(
        models.Voluntario.activo.is_(True),
        models.Voluntario.estatus_operativo == models.EstatusOperativo.ACTIVO,
        models.User.is_active.is_(True),
        models.User.role == models.UserRole.VOLUNTARIO,
    ).all()
    for voluntario in voluntarios:
        nombre = _normalizar_nombre_persona(
            f"{voluntario.nombre} {voluntario.apellido}"
        )
        pasilleros.setdefault(nombre, []).append(("voluntario", voluntario))
    coordinadores = db.query(models.User).filter(
        models.User.is_active.is_(True),
        models.User.role == models.UserRole.COORDINADOR_GENERAL,
    ).all()
    for coordinador in coordinadores:
        nombre_coordinador, apellido_coordinador = _nombre_coordinador(coordinador)
        nombre = _normalizar_nombre_persona(
            f"{nombre_coordinador} {apellido_coordinador}"
        )
        pasilleros.setdefault(nombre, []).append(("coordinador_general", coordinador))

    voluntarios_por_nombre = _indexar_voluntarios_por_nombre(db)
    jornadas_validas: list[
        tuple[models.Jornada, models.Institucion, list[models.Voluntario]]
    ] = []
    errores: list[dict[str, str | int]] = []
    for numero_fila, (_, fila) in enumerate(dataframe.iterrows(), start=2):
        if fila.isna().all():
            continue
        try:
            fecha_hora = _obtener_fecha_hora(fila, columnas)
            if not pasillero_obligatorio and fecha_hora <= datetime.now():
                raise ValueError("La fecha y hora de la jornada deben ser futuras.")
            nombre_institucion = str(fila[columna_institucion]).strip()
            coincidencias_institucion = instituciones.get(nombre_institucion.casefold(), [])
            if len(coincidencias_institucion) != 1:
                raise ValueError(
                    f"Institución inexistente o ambigua: {nombre_institucion}."
                )
            institucion = coincidencias_institucion[0]

            pasillero_id = None
            pasillero_coordinador_id = None
            pasillero_nombre = None
            pasillero_apellido = None
            pasillero_alias = None
            if pasillero_obligatorio and (
                columna_pasillero is None or _valor_vacio(fila[columna_pasillero])
            ):
                raise ValueError("El pasillero es obligatorio para registrar el histórico.")
            if columna_pasillero and not _valor_vacio(fila[columna_pasillero]):
                nombre_pasillero = str(fila[columna_pasillero]).strip()
                if nombre_pasillero.casefold() not in {"no asignado", "sin asignar"}:
                    coincidencias_pasillero = pasilleros.get(
                        _normalizar_nombre_persona(nombre_pasillero),
                        [],
                    )
                    if len(coincidencias_pasillero) != 1:
                        raise ValueError(
                            f"Pasillero inexistente o ambiguo: {nombre_pasillero}."
                        )
                    tipo_pasillero, pasillero = coincidencias_pasillero[0]
                    if tipo_pasillero == "voluntario":
                        pasillero_id = pasillero.id
                        pasillero_nombre = pasillero.nombre
                        pasillero_apellido = pasillero.apellido
                        pasillero_alias = pasillero.stage_name
                    else:
                        pasillero_coordinador_id = pasillero.id
                        (
                            pasillero_nombre,
                            pasillero_apellido,
                        ) = _nombre_coordinador(pasillero)
                elif pasillero_obligatorio:
                    raise ValueError("El pasillero es obligatorio para registrar el histórico.")
            if pasillero_obligatorio and (
                pasillero_id is None and pasillero_coordinador_id is None
            ):
                raise ValueError("El pasillero es obligatorio para registrar el histórico.")

            columna_instrucciones = columnas.get("instrucciones") or columnas.get("instructions")
            instrucciones = None
            if columna_instrucciones and not _valor_vacio(fila[columna_instrucciones]):
                instrucciones = str(fila[columna_instrucciones]).strip()

            asistentes_registrados: list[tuple[str, str]] = []
            columna_asistentes = columnas.get("asistentes") or columnas.get("voluntariosasistentes")
            if pasillero_obligatorio and columna_asistentes and not _valor_vacio(
                fila[columna_asistentes]
            ):
                for nombre_completo in str(fila[columna_asistentes]).splitlines():
                    nombre_completo = nombre_completo.strip()
                    partes = nombre_completo.rsplit(maxsplit=1)
                    if len(partes) != 2:
                        raise ValueError(
                            "Cada asistente debe incluir nombre y apellido en una línea."
                        )
                    asistentes_registrados.append((partes[0], partes[1]))
            asistentes_historicos, voluntarios_asistentes = (
                _resolver_asistentes_historicos(
                    asistentes_registrados,
                    voluntarios_por_nombre,
                )
            )

            acompanantes_ninos = _leer_entero_importado(
                fila, columnas, "acompanantesninos", "acompanantesdeninos"
            )
            acompanantes_adultos = _leer_entero_importado(
                fila, columnas, "acompanantesadultos", "acompanantesdeadultos"
            )
            acompanantes_total = _leer_entero_importado(
                fila,
                columnas,
                "acompanantes",
                "acompanantestotal",
                "companions",
                predeterminado=None,
            )
            if acompanantes_total is None:
                acompanantes_total = acompanantes_ninos + acompanantes_adultos

            jornada = models.Jornada(
                fecha_hora=fecha_hora,
                lugar_id=institucion.id,
                Pasillero_id=pasillero_id,
                Pasillero_coordinador_id=pasillero_coordinador_id,
                pasillero_nombre=pasillero_nombre,
                pasillero_apellido=pasillero_apellido,
                pasillero_alias=pasillero_alias,
                estado=(
                    models.EstadoJornada.COMPLETADA
                    if pasillero_obligatorio
                    else models.EstadoJornada.PROGRAMADA
                ),
                instrucciones_convocatoria=instrucciones,
                cerrada_el=datetime.now(UTC).replace(tzinfo=None)
                if pasillero_obligatorio
                else None,
                pacientes_ninos=_leer_entero_importado(
                    fila, columnas, "pacientesninos", "ninos", "children"
                ),
                pacientes_adultos=_leer_entero_importado(
                    fila, columnas, "pacientesadultos", "adultos", "adults"
                ),
                acompanantes=acompanantes_total,
                acompanantes_ninos=acompanantes_ninos,
                acompanantes_adultos=acompanantes_adultos,
                personal_medico=_leer_entero_importado(
                    fila, columnas, "personalmedico", "medicos"
                ),
                personal_enfermeria=_leer_entero_importado(
                    fila, columnas, "personalenfermeria", "enfermeras", "nurses"
                ),
                personal_apoyo=_leer_entero_importado(
                    fila, columnas, "personalapoyo"
                ),
                personal_limpieza=_leer_entero_importado(
                    fila, columnas, "personallimpieza"
                ),
                personal_seguridad=_leer_entero_importado(
                    fila, columnas, "personalseguridad"
                ),
                pisos_visitados=_leer_entero_importado(
                    fila,
                    columnas,
                    "pisosvisitados",
                    "pisosvisitadosopcional",
                    predeterminado=None,
                ),
                emergencia_registrada=(
                    str(fila[columna_emergencia]).strip()
                    if (
                        columna_emergencia := (
                            columnas.get("emergencia")
                            or columnas.get("emergenciaregistrada")
                        )
                    )
                    and not _valor_vacio(fila[columna_emergencia])
                    else None
                ),
                observaciones=(
                    str(fila[columna_observaciones]).strip()
                    if (
                        columna_observaciones := (
                            columnas.get("observaciones")
                            or columnas.get("observacionesdelavisita")
                        )
                    )
                    and not _valor_vacio(fila[columna_observaciones])
                    else None
                ),
                observaciones_volcada=(
                    str(fila[columna_observaciones_volcada]).strip()
                    if (
                        columna_observaciones_volcada := (
                            columnas.get("observacionesvolcada")
                            or columnas.get("observacionesdelavolcada")
                        )
                    )
                    and not _valor_vacio(fila[columna_observaciones_volcada])
                    else None
                ),
                asistentes_historicos=asistentes_historicos,
            )
            jornadas_validas.append(
                (jornada, institucion, voluntarios_asistentes)
            )
        except (KeyError, TypeError, ValueError) as error:
            errores.append({"fila": numero_fila, "error": str(error)})

    if jornadas_validas:
        try:
            db.add_all(jornada for jornada, _, _ in jornadas_validas)
            db.flush()
            db.add_all(
                models.JornadaAsistencia(
                    jornada_id=jornada.id,
                    user_id=voluntario.user_id,
                    voluntario_id=voluntario.id,
                    asistio=True,
                    asistencia_reportada=True,
                )
                for jornada, _, voluntarios_asistentes in jornadas_validas
                for voluntario in voluntarios_asistentes
            )
            db.commit()
        except IntegrityError as error:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No se pudieron guardar las jornadas importadas por un conflicto de datos.",
            ) from error

        if not pasillero_obligatorio:
            destinatarios = [
                voluntario.email for voluntario in obtener_voluntarios_notificables(db)
            ]
            for jornada, institucion, _ in jornadas_validas:
                background_tasks.add_task(
                    email_service.enviar_alerta_jornada,
                    destinatarios=destinatarios,
                    **_datos_alerta(jornada, institucion),
                )

    return {
        "importadas": len(jornadas_validas),
        "filas_validas": len(jornadas_validas),
        "errores": errores,
    }


@router.post("/historico/importar")
async def importar_jornadas_historicas(
    background_tasks: BackgroundTasks,
    archivo: UploadFile = File(...),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    return await importar_jornadas(
        background_tasks=background_tasks,
        archivo=archivo,
        pasillero_obligatorio=True,
        db=db,
        current_user=current_user,
    )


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
    return _crear_jornada(data, background_tasks, db)


def _crear_jornada(
    data: schemas.JornadaCreate,
    background_tasks: BackgroundTasks,
    db: Session,
) -> models.Jornada:
    fecha_hora = data.fecha_hora or _combinar_fecha_hora(data.fecha, data.hora)
    _validar_fecha_jornada_futura(fecha_hora)

    institucion = db.query(models.Institucion).filter(
        models.Institucion.id == data.lugar_id,
        models.Institucion.is_active.is_(True),
    ).first()
    if not institucion:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La institución no existe o está inactiva.",
        )

    pasillero, coordinador_pasillero = _resolver_pasillero(
        db,
        data.Pasillero_id,
        data.Pasillero_coordinador_id,
    )

    instrucciones = data.instrucciones if data.instrucciones is not None else data.instrucciones_convocatoria
    jornada = models.Jornada(
        fecha_hora=fecha_hora,
        lugar_id=data.lugar_id,
        Pasillero_id=pasillero.id if pasillero else None,
        Pasillero_coordinador_id=(
            coordinador_pasillero.id if coordinador_pasillero else None
        ),
        pasillero_nombre=(
            (
                pasillero.nombre
                if pasillero
                else _nombre_coordinador(coordinador_pasillero)[0]
            )
            if pasillero or coordinador_pasillero
            else None
        ),
        pasillero_apellido=(
            (
                pasillero.apellido
                if pasillero
                else _nombre_coordinador(coordinador_pasillero)[1]
            )
            if pasillero or coordinador_pasillero
            else None
        ),
        pasillero_alias=pasillero.stage_name if pasillero else None,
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


@router.post(
    "/historico",
    response_model=schemas.JornadaOut,
    status_code=status.HTTP_201_CREATED,
)
def crear_jornada_historica(
    data: schemas.JornadaHistoricaCreate,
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

    pasillero, coordinador_pasillero = _resolver_pasillero(
        db,
        data.Pasillero_id,
        data.Pasillero_coordinador_id,
    )
    try:
        asistentes_historicos, voluntarios_asistentes = (
            _resolver_asistentes_historicos(
                [(asistente.nombre, asistente.apellido) for asistente in data.asistentes],
                _indexar_voluntarios_por_nombre(db),
            )
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

    jornada = models.Jornada(
        fecha_hora=fecha_hora,
        lugar_id=data.lugar_id,
        Pasillero_id=pasillero.id if pasillero else None,
        Pasillero_coordinador_id=(
            coordinador_pasillero.id if coordinador_pasillero else None
        ),
        pasillero_nombre=(
            (
                pasillero.nombre
                if pasillero
                else _nombre_coordinador(coordinador_pasillero)[0]
            )
        ),
        pasillero_apellido=(
            (
                pasillero.apellido
                if pasillero
                else _nombre_coordinador(coordinador_pasillero)[1]
            )
        ),
        pasillero_alias=pasillero.stage_name if pasillero else None,
        estado=models.EstadoJornada.COMPLETADA,
        cerrada_el=datetime.now(UTC).replace(tzinfo=None),
        instrucciones_convocatoria=data.instrucciones or data.instrucciones_convocatoria,
        pacientes_ninos=data.pacientes_ninos,
        pacientes_adultos=data.pacientes_adultos,
        acompanantes=(
            data.acompanantes
            if data.acompanantes is not None
            else data.acompanantes_ninos + data.acompanantes_adultos
        ),
        acompanantes_ninos=data.acompanantes_ninos,
        acompanantes_adultos=data.acompanantes_adultos,
        personal_medico=data.personal_medico,
        personal_enfermeria=data.personal_enfermeria,
        personal_apoyo=data.personal_apoyo,
        personal_limpieza=data.personal_limpieza,
        personal_seguridad=data.personal_seguridad,
        pisos_visitados=data.pisos_visitados,
        emergencia_registrada=data.emergencia_registrada,
        observaciones=data.observaciones,
        observaciones_volcada=data.observaciones_volcada,
        asistentes_historicos=asistentes_historicos,
    )
    db.add(jornada)
    db.flush()
    db.add_all(
        models.JornadaAsistencia(
            jornada_id=jornada.id,
            user_id=voluntario.user_id,
            voluntario_id=voluntario.id,
            asistio=True,
            asistencia_reportada=True,
        )
        for voluntario in voluntarios_asistentes
    )
    db.commit()
    db.refresh(jornada)
    return jornada


@router.get("/", response_model=list[schemas.JornadaOut])
def listar_jornadas(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    return db.query(models.Jornada).order_by(models.Jornada.fecha_hora.desc()).all()


@router.get(
    "/pasilleros-disponibles",
    response_model=list[schemas.PasilleroOptionOut],
)
def listar_pasilleros_disponibles(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    voluntarios = db.query(models.Voluntario).join(
        models.User,
        models.User.id == models.Voluntario.user_id,
    ).filter(
        models.Voluntario.activo.is_(True),
        models.Voluntario.estatus_operativo == models.EstatusOperativo.ACTIVO,
        models.User.is_active.is_(True),
        models.User.role == models.UserRole.VOLUNTARIO,
    ).order_by(models.Voluntario.apellido, models.Voluntario.nombre).all()
    coordinadores = db.query(models.User).filter(
        models.User.is_active.is_(True),
        models.User.role == models.UserRole.COORDINADOR_GENERAL,
    ).order_by(models.User.apellido, models.User.nombre).all()
    return [
        schemas.PasilleroOptionOut(
            id=voluntario.id,
            tipo="voluntario",
            nombre=voluntario.nombre,
            apellido=voluntario.apellido,
            stage_name=voluntario.stage_name,
        )
        for voluntario in voluntarios
    ] + [
        schemas.PasilleroOptionOut(
            id=coordinador.id,
            tipo="coordinador_general",
            nombre=_nombre_coordinador(coordinador)[0],
            apellido=_nombre_coordinador(coordinador)[1],
            stage_name=(
                coordinador.voluntario.stage_name
                if coordinador.voluntario
                else None
            ),
        )
        for coordinador in coordinadores
    ]


def _obtener_jornada_control(
    jornada_id: int,
    db: Session,
    current_user: models.User,
    *,
    exigir_activa: bool = False,
) -> models.Jornada:
    jornada = db.query(models.Jornada).filter(
        models.Jornada.id == jornada_id,
    ).first()
    if not jornada:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Jornada no encontrada.")

    voluntario = db.query(models.Voluntario).filter(
        models.Voluntario.user_id == current_user.id,
        models.Voluntario.activo.is_(True),
        models.Voluntario.estatus_operativo == models.EstatusOperativo.ACTIVO,
    ).first()
    es_pasillero = voluntario is not None and jornada.Pasillero_id == voluntario.id
    es_pasillero = es_pasillero or (
        current_user.role == models.UserRole.COORDINADOR_GENERAL
        and jornada.Pasillero_coordinador_id == current_user.id
    )
    if not es_pasillero:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el pasillero asignado puede acceder a este control.",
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
    filtros_pasillero = []
    if current_user.role == models.UserRole.COORDINADOR_GENERAL:
        filtros_pasillero.append(
            models.Jornada.Pasillero_coordinador_id == current_user.id
        )
        voluntario = db.query(models.Voluntario).filter(
            models.Voluntario.user_id == current_user.id,
            models.Voluntario.activo.is_(True),
            models.Voluntario.estatus_operativo == models.EstatusOperativo.ACTIVO,
        ).first()
        if voluntario:
            filtros_pasillero.append(
                models.Jornada.Pasillero_id == voluntario.id
            )
    elif current_user.role == models.UserRole.VOLUNTARIO:
        voluntario = db.query(models.Voluntario).filter(
            models.Voluntario.user_id == current_user.id,
            models.Voluntario.activo.is_(True),
            models.Voluntario.estatus_operativo == models.EstatusOperativo.ACTIVO,
        ).first()
        if not voluntario:
            return []
        filtros_pasillero.append(models.Jornada.Pasillero_id == voluntario.id)
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta vista está disponible para el pasillero asignado.",
        )

    jornadas = db.query(
        models.Jornada,
        models.Institucion.nombre_lugar,
    ).join(
        models.Institucion,
        models.Institucion.id == models.Jornada.lugar_id,
    ).filter(
        or_(*filtros_pasillero),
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


@router.patch("/{jornada_id}", response_model=schemas.JornadaActualizacionOut)
async def actualizar_jornada(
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
    if "estado" in cambios and data.estado == models.EstadoJornada.POSPUESTA:
        if data.fecha_hora is not None:
            nueva_fecha_hora = data.fecha_hora
        elif data.fecha is not None and data.hora is not None:
            nueva_fecha_hora = _combinar_fecha_hora(data.fecha, data.hora)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Indique la nueva fecha y hora para posponer la jornada.",
            )
        _validar_fecha_jornada_futura(nueva_fecha_hora)
    elif data.fecha_hora is not None:
        _validar_fecha_jornada_futura(data.fecha_hora)
    elif data.fecha is not None and data.hora is not None:
        _validar_fecha_jornada_futura(_combinar_fecha_hora(data.fecha, data.hora))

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
        pasillero = _validar_pasillero(db, data.Pasillero_id)
        jornada.Pasillero_id = pasillero.id if pasillero else None
        jornada.Pasillero_coordinador_id = None
        jornada.pasillero_nombre = pasillero.nombre if pasillero else None
        jornada.pasillero_apellido = pasillero.apellido if pasillero else None
        jornada.pasillero_alias = pasillero.stage_name if pasillero else None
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
    errores_notificacion = None
    if destinatarios and institucion:
        datos_alerta = {
            "destinatarios": destinatarios,
            **_datos_alerta(jornada, institucion),
            "cambio": True,
            "cancelada": jornada.estado == models.EstadoJornada.CANCELADA,
        }
        if jornada.estado == models.EstadoJornada.POSPUESTA:
            errores_notificacion = await email_service.enviar_alerta_jornada(
                **datos_alerta,
            )
        else:
            background_tasks.add_task(
                email_service.enviar_alerta_jornada,
                **datos_alerta,
            )
    return schemas.JornadaActualizacionOut(
        **schemas.JornadaOut.model_validate(jornada).model_dump(),
        destinatarios_notificacion=len(destinatarios),
        errores_notificacion=errores_notificacion,
    )


@router.patch("/{jornada_id}/pasillero", response_model=schemas.JornadaOut)
def asignar_pasillero_jornada(
    jornada_id: int,
    data: schemas.JornadaPasilleroUpdate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(require_coordinador_general),
):
    jornada = db.query(models.Jornada).filter(
        models.Jornada.id == jornada_id,
    ).first()
    if jornada is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Jornada no encontrada.",
        )
    if jornada.estado not in (
        models.EstadoJornada.PROGRAMADA,
        models.EstadoJornada.POSPUESTA,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Solo se pueden asignar pasilleros a jornadas programadas o pospuestas.",
        )

    tipo_pasillero = data.pasillero_tipo or "voluntario"
    if data.pasillero_id is None:
        jornada.Pasillero_id = None
        jornada.Pasillero_coordinador_id = None
        jornada.pasillero_nombre = None
        jornada.pasillero_apellido = None
        jornada.pasillero_alias = None
    elif tipo_pasillero not in {"voluntario", "coordinador_general"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El tipo de pasillero no es válido.",
        )
    else:
        pasillero, coordinador = _resolver_pasillero(
            db,
            data.pasillero_id if tipo_pasillero == "voluntario" else None,
            data.pasillero_id if tipo_pasillero == "coordinador_general" else None,
        )
        jornada.Pasillero_id = pasillero.id if pasillero else None
        jornada.Pasillero_coordinador_id = coordinador.id if coordinador else None
        nombre_coordinador, apellido_coordinador = (
            _nombre_coordinador(coordinador) if coordinador else (None, None)
        )
        jornada.pasillero_nombre = (
            pasillero.nombre if pasillero else nombre_coordinador
        )
        jornada.pasillero_apellido = (
            pasillero.apellido if pasillero else apellido_coordinador
        )
        jornada.pasillero_alias = pasillero.stage_name if pasillero else None
    db.commit()
    db.refresh(jornada)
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
    if jornada.Pasillero_id is None and jornada.Pasillero_coordinador_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Asigna un pasillero antes de cerrar la jornada para conservar la trazabilidad.",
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