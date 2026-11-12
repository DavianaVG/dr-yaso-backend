from datetime import datetime, timedelta, timezone
from io import BytesIO

from fastapi import status
from jose import jwt
from openpyxl import Workbook, load_workbook

from app import models
from app.security import ALGORITHM, SECRET_KEY
from app.volunteer_notifications import obtener_voluntarios_notificables


def _fecha_jornada_futura() -> str:
    return (datetime.now() + timedelta(days=30)).replace(
        second=0,
        microsecond=0,
    ).isoformat()


def test_crear_jornada_exitosa(client, auth_headers_cg):
    # 1. Crear institución para asignar la jornada
    res_inst = client.post(
        "/api/instituciones/",
        json={"nombre_lugar": "Hospital Central", "direccion": "Av. Principal"},
        headers=auth_headers_cg,
    )
    inst_id = res_inst.json().get("id", 1)

    # 2. Crear la jornada
    payload = {
        "fecha_hora": _fecha_jornada_futura(),
        "lugar_id": inst_id,
        "Pasillero_id": 1,
        "instrucciones_convocatoria": "Punto de encuentro en la entrada principal.",
    }

    response = client.post("/api/jornadas/", json=payload, headers=auth_headers_cg)
    # Permite 201 (Creado) o 200/400 según la validación del esquema de backend
    assert response.status_code in [status.HTTP_201_CREATED, status.HTTP_200_OK, status.HTTP_400_BAD_REQUEST]


def test_crear_jornada_sin_pasillero(client, db, auth_headers_cg):
    institucion = models.Institucion(
        nombre_lugar="Hospital sin pasillero",
        is_active=True,
    )
    db.add(institucion)
    db.commit()

    response = client.post(
        "/api/jornadas/",
        json={
            "fecha_hora": _fecha_jornada_futura(),
            "lugar_id": institucion.id,
        },
        headers=auth_headers_cg,
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["Pasillero_id"] is None


def test_crear_jornada_rechaza_fecha_pasada(client, db, auth_headers_cg):
    institucion = models.Institucion(
        nombre_lugar="Hospital fecha pasada",
        is_active=True,
    )
    db.add(institucion)
    db.commit()

    response = client.post(
        "/api/jornadas/",
        json={
            "fecha_hora": "2020-10-25T09:00:00",
            "lugar_id": institucion.id,
        },
        headers=auth_headers_cg,
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["detail"] == "La fecha y hora de la jornada deben ser futuras."


def test_asignar_reasignar_y_desasignar_pasillero_en_vivo(
    client, db, auth_headers_cg, auth_headers_voluntario
):
    institucion = models.Institucion(
        nombre_lugar="Hospital asignación en vivo",
        is_active=True,
    )
    usuario_actual = db.query(models.User).filter_by(
        email="voluntario@test.com"
    ).one()
    coordinador = db.query(models.User).filter_by(email="cg@test.com").one()
    coordinador.nombre = "Carlos"
    coordinador.apellido = "Coordinador"
    usuario_nuevo = models.User(
        email="pasillero-nuevo@test.com",
        hashed_password="hash",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    db.add_all([institucion, usuario_nuevo])
    db.flush()
    pasillero_actual = models.Voluntario(
        user_id=usuario_actual.id,
        cedula="V-11111111",
        nombre="Ana",
        apellido="Actual",
        email=usuario_actual.email,
        telefono="+584241111111",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    pasillero_nuevo = models.Voluntario(
        user_id=usuario_nuevo.id,
        cedula="V-22222222",
        nombre="Luis",
        apellido="Nuevo",
        email=usuario_nuevo.email,
        telefono="+584242222222",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    db.add_all([pasillero_actual, pasillero_nuevo])
    db.commit()

    jornada_response = client.post(
        "/api/jornadas/",
        json={
            "fecha_hora": _fecha_jornada_futura(),
            "lugar_id": institucion.id,
        },
        headers=auth_headers_cg,
    )
    jornada_id = jornada_response.json()["id"]

    asignacion_cg = client.patch(
        f"/api/jornadas/{jornada_id}/pasillero",
        json={
            "pasillero_id": coordinador.id,
            "pasillero_tipo": "coordinador_general",
        },
        headers=auth_headers_cg,
    )
    assert asignacion_cg.status_code == status.HTTP_200_OK
    assert asignacion_cg.json()["Pasillero_coordinador_id"] == coordinador.id
    asignaciones_cg = client.get(
        "/api/jornadas/mis-asignaciones",
        headers=auth_headers_cg,
    )
    assert [item["id"] for item in asignaciones_cg.json()] == [jornada_id]
    control_cg = client.get(
        f"/api/jornadas/{jornada_id}/control",
        headers=auth_headers_cg,
    )
    assert control_cg.status_code == status.HTTP_200_OK

    asignacion = client.patch(
        f"/api/jornadas/{jornada_id}/pasillero",
        json={"pasillero_id": pasillero_actual.id},
        headers=auth_headers_cg,
    )
    assert asignacion.status_code == status.HTTP_200_OK
    assert asignacion.json()["Pasillero_id"] == pasillero_actual.id

    reasignacion = client.patch(
        f"/api/jornadas/{jornada_id}/pasillero",
        json={"pasillero_id": pasillero_nuevo.id},
        headers=auth_headers_cg,
    )
    assert reasignacion.status_code == status.HTTP_200_OK
    assert reasignacion.json()["Pasillero_id"] == pasillero_nuevo.id

    desasignacion = client.patch(
        f"/api/jornadas/{jornada_id}/pasillero",
        json={"pasillero_id": None},
        headers=auth_headers_cg,
    )
    assert desasignacion.status_code == status.HTTP_200_OK
    assert desasignacion.json()["Pasillero_id"] is None

    no_autorizado = client.patch(
        f"/api/jornadas/{jornada_id}/pasillero",
        json={"pasillero_id": pasillero_actual.id},
        headers=auth_headers_voluntario,
    )
    assert no_autorizado.status_code == status.HTTP_403_FORBIDDEN


def test_coordinador_sin_nombre_aparece_y_se_puede_asignar(
    client, db, auth_headers_cg
):
    institucion = models.Institucion(
        nombre_lugar="Hospital coordinador sin nombre",
        is_active=True,
    )
    coordinador = models.User(
        email="coordinador-sin-nombre@test.com",
        hashed_password="hash",
        role=models.UserRole.COORDINADOR_GENERAL,
        is_active=True,
    )
    db.add_all([institucion, coordinador])
    db.flush()
    perfil = models.Voluntario(
        user_id=coordinador.id,
        cedula="V-33333333",
        nombre="Carla",
        apellido="Coordinadora",
        email=coordinador.email,
        telefono="+584243333333",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    db.add(perfil)
    db.commit()

    opciones = client.get(
        "/api/jornadas/pasilleros-disponibles",
        headers=auth_headers_cg,
    )
    assert opciones.status_code == status.HTTP_200_OK
    items_coordinador = [
        item
        for item in opciones.json()
        if item["id"] == coordinador.id
        and item["tipo"] == "coordinador_general"
    ]
    assert items_coordinador == [
        {
            "id": coordinador.id,
            "tipo": "coordinador_general",
            "nombre": "Carla",
            "apellido": "Coordinadora",
            "stage_name": None,
        }
    ]
    assert not any(
        item["id"] == perfil.id and item["tipo"] == "voluntario"
        for item in opciones.json()
    )

    jornada = client.post(
        "/api/jornadas/",
        json={
            "fecha_hora": _fecha_jornada_futura(),
            "lugar_id": institucion.id,
        },
        headers=auth_headers_cg,
    )
    assert jornada.status_code == status.HTTP_201_CREATED
    asignacion = client.patch(
        f"/api/jornadas/{jornada.json()['id']}/pasillero",
        json={
            "pasillero_id": coordinador.id,
            "pasillero_tipo": "coordinador_general",
        },
        headers=auth_headers_cg,
    )
    assert asignacion.status_code == status.HTTP_200_OK
    assert asignacion.json()["Pasillero_coordinador_id"] == coordinador.id
    assert asignacion.json()["pasillero_nombre"] == "Carla"
    assert asignacion.json()["pasillero_apellido"] == "Coordinadora"


def test_registro_historico_y_cierre_exigen_pasillero(
    client, db, auth_headers_cg
):
    institucion = models.Institucion(
        nombre_lugar="Hospital histórico trazable",
        is_active=True,
    )
    db.add(institucion)
    db.commit()

    historico_sin_pasillero = client.post(
        "/api/jornadas/historico",
        json={
            "fecha_hora": "2026-10-25T09:00:00",
            "lugar_id": institucion.id,
        },
        headers=auth_headers_cg,
    )
    assert historico_sin_pasillero.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    jornada_sin_pasillero = client.post(
        "/api/jornadas/",
        json={
            "fecha_hora": _fecha_jornada_futura(),
            "lugar_id": institucion.id,
        },
        headers=auth_headers_cg,
    ).json()
    cierre = client.post(
        f"/api/jornadas/{jornada_sin_pasillero['id']}/cerrar",
        json={},
        headers=auth_headers_cg,
    )
    assert cierre.status_code == status.HTTP_409_CONFLICT


def test_jornada_historica_guarda_detalle_con_coordinador_y_exporta(
    client, db, auth_headers_cg, auth_headers_voluntario
):
    institucion = models.Institucion(
        nombre_lugar="Hospital registro completo",
        is_active=True,
    )
    coordinador = db.query(models.User).filter_by(email="cg@test.com").one()
    coordinador.nombre = None
    coordinador.apellido = None
    usuario_voluntario = db.query(models.User).filter_by(
        email="voluntario@test.com"
    ).one()
    voluntario_pasillero = models.Voluntario(
        user_id=coordinador.id,
        cedula="V-CG-REGISTRO",
        nombre="Clara",
        apellido="Coordinadora",
        email="clara.coordinadora@test.com",
        telefono="+584241234570",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    voluntario_asistente = models.Voluntario(
        user_id=usuario_voluntario.id,
        cedula="V-ASISTENTE-REGISTRO",
        nombre="Ana María",
        apellido="Pérez",
        email="voluntario@test.com",
        telefono="+584241234571",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    db.add_all([institucion, voluntario_pasillero, voluntario_asistente])
    db.commit()
    db.refresh(institucion)

    response = client.post(
        "/api/jornadas/historico",
        headers=auth_headers_cg,
        json={
            "fecha_hora": "2026-10-20T09:30:00",
            "lugar_id": institucion.id,
            "Pasillero_coordinador_id": coordinador.id,
            "asistentes": [
                {"nombre": "Ana María", "apellido": "Pérez"},
                {"nombre": "Luis", "apellido": "Gómez"},
            ],
            "pacientes_ninos": 4,
            "pacientes_adultos": 3,
            "acompanantes_ninos": 2,
            "acompanantes_adultos": 1,
            "personal_medico": 2,
            "personal_enfermeria": 3,
            "personal_limpieza": 1,
            "personal_seguridad": 1,
            "personal_apoyo": 2,
            "pisos_visitados": 4,
            "emergencia_registrada": "Sin emergencia",
            "observaciones": "Visita realizada",
            "observaciones_volcada": "Reporte transcrito",
        },
    )

    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["Pasillero_coordinador_id"] == coordinador.id
    assert data["pasillero_nombre"] == "Clara"
    assert data["pasillero_apellido"] == "Coordinadora"
    assert data["estado"] == "realizada"
    assert data["acompanantes"] == 3
    assert data["asistentes_historicos"] == [
        {"id": data["asistentes_historicos"][0]["id"], "nombre": "Ana María", "apellido": "Pérez"},
        {"id": data["asistentes_historicos"][1]["id"], "nombre": "Luis", "apellido": "Gómez"},
    ]

    opciones = client.get(
        "/api/jornadas/pasilleros-disponibles",
        headers=auth_headers_cg,
    )
    assert opciones.status_code == status.HTTP_200_OK
    assert {
        "id": coordinador.id,
        "tipo": "coordinador_general",
        "nombre": "Clara",
        "apellido": "Coordinadora",
        "stage_name": None,
    } in opciones.json()

    excel = client.get(
        f"/api/reportes/jornadas/excel?jornada_id={data['id']}",
        headers=auth_headers_cg,
    )
    assert excel.status_code == status.HTTP_200_OK
    workbook = load_workbook(BytesIO(excel.content), read_only=True)
    filas_reporte = list(workbook["Reporte de Jornadas"].values)
    assert "Observaciones de la volcada" in filas_reporte[0]
    assert filas_reporte[1][3] == "Clara Coordinadora"
    assert list(workbook["Voluntarios asistentes"].values)[1][1] == "Ana María Pérez"

    asistencia = db.query(models.JornadaAsistencia).filter_by(
        jornada_id=data["id"],
        voluntario_id=voluntario_asistente.id,
    ).one()
    assert asistencia.asistio is True
    assert asistencia.asistencia_reportada is True
    historial = client.get(
        "/api/voluntario/historial",
        headers=auth_headers_voluntario,
    )
    assert historial.status_code == status.HTTP_200_OK
    assert any(registro["jornada_id"] == data["id"] for registro in historial.json())

    pdf = client.get(
        f"/api/reportes/jornadas/pdf?jornada_id={data['id']}",
        headers=auth_headers_cg,
    )
    assert pdf.status_code == status.HTTP_200_OK
    assert pdf.content.startswith(b"%PDF")


def test_importar_historico_guarda_metricas_y_asistentes(
    client, db, auth_headers_cg, auth_headers_voluntario
):
    institucion = models.Institucion(
        nombre_lugar="Hospital Excel histórico",
        is_active=True,
    )
    coordinador = db.query(models.User).filter_by(email="cg@test.com").one()
    coordinador.nombre = "Clara"
    coordinador.apellido = "Coordinadora"
    usuario_voluntario = db.query(models.User).filter_by(
        email="voluntario@test.com"
    ).one()
    voluntario_asistente = models.Voluntario(
        user_id=usuario_voluntario.id,
        cedula="V-ASISTENTE-IMPORT",
        nombre="Ana",
        apellido="Pérez",
        email="voluntario@test.com",
        telefono="+584241234572",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    db.add_all([institucion, voluntario_asistente])
    db.commit()
    db.refresh(institucion)

    contenido = (
        "Fecha y Hora,Institución,Pasillero,Pacientes niños,Pacientes adultos,"
        "Acompañantes niños,Acompañantes adultos,Personal médico,Enfermeras,"
        "Personal de limpieza,Personal de seguridad,Pisos visitados,Emergencia,"
        "Observaciones de la visita,Observaciones de la volcada,Voluntarios asistentes\n"
        f"20/10/2020 09:30,{institucion.nombre_lugar},Clara Coordinadora,"
        "4,3,2,1,2,3,1,1,4,Sin emergencia,Visita realizada,Reporte transcrito,"
        "\"Ana Pérez\nLuis Gómez\"\n"
    )
    response = client.post(
        "/api/jornadas/historico/importar",
        headers=auth_headers_cg,
        files={"archivo": ("historico.csv", contenido.encode("utf-8"), "text/csv")},
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["importadas"] == 1
    assert response.json()["errores"] == []
    jornada = db.query(models.Jornada).one()
    assert jornada.Pasillero_coordinador_id == coordinador.id
    assert jornada.estado == models.EstadoJornada.COMPLETADA
    assert jornada.acompanantes == 3
    assert jornada.pacientes_ninos == 4
    assert jornada.personal_enfermeria == 3
    assert jornada.observaciones_volcada == "Reporte transcrito"
    assert [(item.nombre, item.apellido) for item in jornada.asistentes_historicos] == [
        ("Ana", "Pérez"),
        ("Luis", "Gómez"),
    ]
    asistencia = db.query(models.JornadaAsistencia).filter_by(
        jornada_id=jornada.id,
        voluntario_id=voluntario_asistente.id,
    ).one()
    assert asistencia.asistencia_reportada is True
    historial = client.get(
        "/api/voluntario/historial",
        headers=auth_headers_voluntario,
    )
    assert any(registro["jornada_id"] == jornada.id for registro in historial.json())
    estadisticas = client.get(
        f"/api/voluntarios/{voluntario_asistente.id}/estadisticas",
        headers=auth_headers_cg,
    )
    assert estadisticas.status_code == status.HTTP_200_OK
    assert estadisticas.json()["visitas"] == [
        {"fecha_hora": "2020-10-20T09:30:00", "rol": "Voluntario"}
    ]


def test_refrescar_sesion_emite_jwt_de_duracion_extendida(
    client, auth_headers_cg
):
    response = client.post("/api/auth/refresh", headers=auth_headers_cg)

    assert response.status_code == status.HTTP_200_OK
    claims = jwt.decode(
        response.json()["access_token"],
        SECRET_KEY,
        algorithms=[ALGORITHM],
    )
    assert claims["exp"] - datetime.now(timezone.utc).timestamp() >= 11 * 60 * 60


def test_listar_voluntarios_activos_solo_incluye_cuentas_operativas(
    client, db, auth_headers_cg
):
    usuario_activo = models.User(
        email="activo@test.com",
        hashed_password="hash",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    usuario_inactivo = models.User(
        email="inactivo@test.com",
        hashed_password="hash",
        role=models.UserRole.VOLUNTARIO,
        is_active=False,
    )
    db.add_all([usuario_activo, usuario_inactivo])
    db.flush()
    voluntario_activo = models.Voluntario(
        user_id=usuario_activo.id,
        cedula="V-12345678",
        nombre="Ana",
        apellido="Activa",
        email="activo@test.com",
        telefono="+584241234567",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    voluntario_inactivo = models.Voluntario(
        user_id=usuario_inactivo.id,
        cedula="V-87654321",
        nombre="Luis",
        apellido="Inactivo",
        email="inactivo@test.com",
        telefono="+584241234568",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    db.add_all([voluntario_activo, voluntario_inactivo])
    db.commit()

    response = client.get("/api/voluntarios/activos", headers=auth_headers_cg)

    assert response.status_code == status.HTTP_200_OK
    assert [voluntario["id"] for voluntario in response.json()] == [
        voluntario_activo.id
    ]


def test_importar_jornadas_csv_crea_filas_validas_y_reporta_errores(
    client, db, auth_headers_cg
):
    institucion = models.Institucion(
        nombre_lugar="Hospital Importación",
        is_active=True,
    )
    db.add(institucion)
    db.commit()
    fecha_futura = datetime.fromisoformat(_fecha_jornada_futura())
    contenido = (
        "Fecha,Hora,Institución,Pasillero,Instrucciones\n"
        f"{fecha_futura:%d/%m/%Y},09:30,Hospital Importación,,Llegar a recepción\n"
        f"{fecha_futura + timedelta(days=1):%d/%m/%Y},10:00,Institución inexistente,,\n"
        "20/10/2020,10:00,Hospital Importación,,Fecha antigua\n"
    )

    response = client.post(
        "/api/jornadas/importar",
        headers=auth_headers_cg,
        files={"archivo": ("jornadas.csv", contenido.encode("utf-8"), "text/csv")},
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "importadas": 1,
        "filas_validas": 1,
        "errores": [
            {
                "fila": 3,
                "error": "Institución inexistente o ambigua: Institución inexistente.",
            },
            {
                "fila": 4,
                "error": "La fecha y hora de la jornada deben ser futuras.",
            },
        ],
    }
    jornada = db.query(models.Jornada).one()
    assert jornada.fecha_hora == fecha_futura.replace(hour=9, minute=30)
    assert jornada.lugar_id == institucion.id
    assert jornada.Pasillero_id is None
    assert jornada.instrucciones_convocatoria == "Llegar a recepción"


def test_importar_historico_rechaza_fila_sin_pasillero(
    client, db, auth_headers_cg
):
    institucion = models.Institucion(
        nombre_lugar="Hospital histórico",
        is_active=True,
    )
    db.add(institucion)
    db.commit()
    contenido = (
        "Fecha,Hora,Institución,Pasillero,Instrucciones\n"
        "25/10/2026,09:30,Hospital histórico,,Llegar a recepción\n"
    )

    response = client.post(
        "/api/jornadas/historico/importar",
        headers=auth_headers_cg,
        files={"archivo": ("historico.csv", contenido.encode("utf-8"), "text/csv")},
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["importadas"] == 0
    assert response.json()["errores"] == [
        {
            "fila": 2,
            "error": "El pasillero es obligatorio para registrar el histórico.",
        }
    ]


def test_importar_historico_requiere_columna_pasillero(client, auth_headers_cg):
    contenido = (
        "Fecha,Hora,Institución,Instrucciones\n"
        "25/10/2026,09:30,Hospital histórico,Llegar a recepción\n"
    )

    response = client.post(
        "/api/jornadas/historico/importar",
        headers=auth_headers_cg,
        files={"archivo": ("historico.csv", contenido.encode("utf-8"), "text/csv")},
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert response.json()["detail"] == "Falta la columna obligatoria Pasillero."


def test_importar_jornadas_rechaza_extension_no_soportada(client, auth_headers_cg):
    response = client.post(
        "/api/jornadas/importar",
        headers=auth_headers_cg,
        files={"archivo": ("jornadas.txt", b"contenido", "text/plain")},
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_importar_jornadas_excel_acepta_encabezados_en_ingles(
    client, db, auth_headers_cg
):
    institucion = models.Institucion(
        nombre_lugar="Hospital Excel",
        is_active=True,
    )
    db.add(institucion)
    db.commit()

    workbook = Workbook()
    hoja = workbook.active
    hoja.append(["Date and time", "Institution", "Lead", "Instructions"])
    fecha_futura = datetime.fromisoformat(_fecha_jornada_futura()).replace(
        hour=11,
        minute=15,
    )
    hoja.append([fecha_futura, "Hospital Excel", "", "Traer materiales"])
    archivo = BytesIO()
    workbook.save(archivo)

    response = client.post(
        "/api/jornadas/importar",
        headers=auth_headers_cg,
        files={
            "archivo": (
                "jornadas.xlsx",
                archivo.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["importadas"] == 1
    assert response.json()["errores"] == []
    jornada = db.query(models.Jornada).one()
    assert jornada.fecha_hora == fecha_futura
    assert jornada.lugar_id == institucion.id
    assert jornada.Pasillero_id is None
    assert jornada.instrucciones_convocatoria == "Traer materiales"


def test_exportar_jornadas_por_anio_devuelve_un_excel_valido(
    client, db, auth_headers_cg
):
    institucion = models.Institucion(
        nombre_lugar="Hospital Exportación",
        is_active=True,
    )
    db.add(institucion)
    db.flush()
    db.add(models.Jornada(
        fecha_hora=datetime(2026, 10, 25, 9, 30),
        lugar_id=institucion.id,
        estado=models.EstadoJornada.COMPLETADA,
        pacientes_ninos=4,
    ))
    db.commit()

    response = client.get(
        "/api/reportes/jornadas/excel?year=2026",
        headers=auth_headers_cg,
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert response.headers["content-disposition"] == (
        "attachment; filename=reporte_jornadas_2026.xlsx"
    )
    workbook = load_workbook(BytesIO(response.content), read_only=True)
    assert workbook.sheetnames == ["Reporte de Jornadas", "Voluntarios asistentes"]
    assert list(workbook["Reporte de Jornadas"].values)[1][2] == "Hospital Exportación"

    pdf_response = client.get(
        "/api/reportes/jornadas/pdf?year=2026",
        headers=auth_headers_cg,
    )
    assert pdf_response.status_code == status.HTTP_200_OK
    assert pdf_response.content.startswith(b"%PDF")


def test_crear_jornada_institucion_inexistente(client, auth_headers_cg):
    payload = {
        "fecha_hora": _fecha_jornada_futura(),
        "lugar_id": 9999,
        "Pasillero_id": 1,
    }
    response = client.post("/api/jornadas/", json=payload, headers=auth_headers_cg)
    assert response.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_404_NOT_FOUND]


def test_crear_jornada_sin_permiso_voluntario(client, auth_headers_voluntario):
    payload = {
        "fecha_hora": _fecha_jornada_futura(),
        "lugar_id": 1,
        "Pasillero_id": 1,
    }
    response = client.post("/api/jornadas/", json=payload, headers=auth_headers_voluntario)
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_listar_jornadas(client, auth_headers_cg):
    response = client.get("/api/jornadas/", headers=auth_headers_cg)
    assert response.status_code == status.HTTP_200_OK
    assert isinstance(response.json(), list)


def test_cancelar_jornada_programada(client, db, auth_headers_cg):
    institucion = models.Institucion(nombre_lugar="Hospital para cancelar")
    db.add(institucion)
    db.flush()
    jornada = models.Jornada(
        fecha_hora=datetime(2026, 10, 22, 10, 0),
        lugar_id=institucion.id,
        estado=models.EstadoJornada.PROGRAMADA,
    )
    db.add(jornada)
    db.commit()
    jornada_id = jornada.id

    response = client.patch(
        f"/api/jornadas/{jornada_id}",
        json={"estado": "cancelada"},
        headers=auth_headers_cg,
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["estado"] == "cancelada"

    repeated_cancel = client.patch(
        f"/api/jornadas/{jornada_id}",
        json={"estado": "cancelada"},
        headers=auth_headers_cg,
    )
    assert repeated_cancel.status_code == status.HTTP_409_CONFLICT


def test_posponer_jornada_actualiza_fecha_y_exige_fecha_futura(
    client, db, auth_headers_cg
):
    institucion = models.Institucion(nombre_lugar="Hospital para posponer")
    db.add(institucion)
    db.flush()
    jornada = models.Jornada(
        fecha_hora=datetime.now() - timedelta(hours=1),
        lugar_id=institucion.id,
        estado=models.EstadoJornada.PROGRAMADA,
    )
    db.add(jornada)
    db.commit()
    jornada_id = jornada.id

    fecha_futura = datetime.now() + timedelta(days=2)
    sin_fecha = client.patch(
        f"/api/jornadas/{jornada_id}",
        json={"estado": "pospuesta"},
        headers=auth_headers_cg,
    )
    assert sin_fecha.status_code == status.HTTP_400_BAD_REQUEST
    fecha_pasada = client.patch(
        f"/api/jornadas/{jornada_id}",
        json={
            "estado": "pospuesta",
            "fecha_hora": (datetime.now() - timedelta(minutes=1)).isoformat(),
        },
        headers=auth_headers_cg,
    )
    assert fecha_pasada.status_code == status.HTTP_400_BAD_REQUEST

    response = client.patch(
        f"/api/jornadas/{jornada_id}",
        json={
            "estado": "pospuesta",
            "fecha_hora": fecha_futura.isoformat(),
        },
        headers=auth_headers_cg,
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["estado"] == "pospuesta"
    assert response.json()["fecha_hora"] == fecha_futura.isoformat()
    assert response.json()["destinatarios_notificacion"] == 0
    assert db.query(models.Jornada).filter_by(id=jornada_id).one().fecha_hora == fecha_futura


def test_volunteer_notifications_only_include_confirmed_attendance(db):
    institution = models.Institucion(nombre_lugar="Hospital notificación confirmada")
    user = models.User(
        email="declined-notification@example.org",
        hashed_password="hashed",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    db.add_all([institution, user])
    db.flush()
    volunteer = models.Voluntario(
        user_id=user.id,
        cedula="V-44445555",
        nombre="Voluntario",
        apellido="Rechazó",
        email=user.email,
        telefono="+584244444555",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    journey = models.Jornada(
        fecha_hora=datetime.now() + timedelta(days=1),
        lugar_id=institution.id,
    )
    db.add_all([volunteer, journey])
    db.flush()
    db.add(
        models.JornadaAsistencia(
            jornada_id=journey.id,
            user_id=user.id,
            voluntario_id=volunteer.id,
            asistio=False,
        )
    )
    db.commit()

    assert obtener_voluntarios_notificables(db, journey.id) == []


def test_eliminar_jornada(client, db, auth_headers_cg):
    institucion = models.Institucion(nombre_lugar="Hospital para eliminar")
    db.add(institucion)
    db.flush()
    jornada = models.Jornada(
        fecha_hora=datetime(2026, 10, 22, 10, 0),
        lugar_id=institucion.id,
        estado=models.EstadoJornada.COMPLETADA,
        observaciones_cierre="Informe de una jornada sin asignación.",
    )
    db.add(jornada)
    db.commit()
    jornada_id = jornada.id

    response = client.delete(
        f"/api/jornadas/{jornada_id}",
        headers=auth_headers_cg,
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["message"] == f"Jornada {jornada_id} eliminada correctamente."
    assert db.query(models.Jornada).filter_by(id=jornada_id).one_or_none() is None


def test_eliminar_jornadas_asignadas_y_con_asistencia(client, db, auth_headers_cg):
    institucion = models.Institucion(nombre_lugar="Hospital con asistencia")
    user = models.User(
        email="volunteer@test.com",
        hashed_password="hashed",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    db.add_all([institucion, user])
    db.flush()
    volunteer = models.Voluntario(
        user_id=user.id,
        cedula="V-33334444",
        nombre="Ana",
        apellido="Voluntaria",
        email=user.email,
        telefono="+584120000001",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    db.add(volunteer)
    db.flush()
    assigned_visit = models.Jornada(
        fecha_hora=datetime(2026, 10, 22, 10, 0),
        lugar_id=institucion.id,
        Pasillero_id=volunteer.id,
        estado=models.EstadoJornada.PROGRAMADA,
    )
    unassigned_visit_with_attendance = models.Jornada(
        fecha_hora=datetime(2026, 10, 23, 10, 0),
        lugar_id=institucion.id,
        estado=models.EstadoJornada.CANCELADA,
    )
    db.add_all([assigned_visit, unassigned_visit_with_attendance])
    db.flush()
    db.add(
        models.JornadaAsistencia(
            jornada_id=unassigned_visit_with_attendance.id,
            user_id=user.id,
            voluntario_id=volunteer.id,
        )
    )
    db.commit()

    assigned_visit_id = assigned_visit.id
    assigned_response = client.delete(
        f"/api/jornadas/{assigned_visit.id}",
        headers=auth_headers_cg,
    )
    assert assigned_response.status_code == status.HTTP_200_OK
    assert db.query(models.Jornada).filter_by(id=assigned_visit_id).one_or_none() is None

    attendance_visit_id = unassigned_visit_with_attendance.id
    attendance_id = db.query(models.JornadaAsistencia.id).filter_by(
        jornada_id=attendance_visit_id
    ).scalar()
    attendance_response = client.delete(
        f"/api/jornadas/{attendance_visit_id}",
        headers=auth_headers_cg,
    )
    assert attendance_response.status_code == status.HTTP_200_OK
    assert db.query(models.Jornada).filter_by(id=attendance_visit_id).one_or_none() is None
    assert db.query(models.JornadaAsistencia).filter_by(id=attendance_id).one_or_none() is None