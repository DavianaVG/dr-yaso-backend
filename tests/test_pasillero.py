from datetime import datetime
from io import BytesIO

from openpyxl import load_workbook
from app import models
from app.security import create_access_token


def _headers(user):
    token = create_access_token(
        data={"sub": user.email, "role": user.role.value}
    )
    return {"Authorization": f"Bearer {token}"}


def test_pasillero_can_view_roster_update_report_and_export_only_assigned_visit(
    client, db, auth_headers_voluntario, auth_headers_cg
):
    pasillero_user = db.query(models.User).filter_by(
        email="voluntario@test.com"
    ).one()
    pasillero = models.Voluntario(
        user_id=pasillero_user.id,
        cedula="V-11111111",
        nombre="Clara",
        apellido="Pasillero",
        stage_name="Risa",
        email="clara@example.com",
        telefono="04120000001",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    confirmado_user = models.User(
        email="confirmado@test.com",
        hashed_password="hashed",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    ausente_user = models.User(
        email="ausente@test.com",
        hashed_password="hashed",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    no_confirmado_user = models.User(
        email="no-confirmado@test.com",
        hashed_password="hashed",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    db.add_all([pasillero, confirmado_user, ausente_user, no_confirmado_user])
    db.flush()
    confirmado = models.Voluntario(
        user_id=confirmado_user.id,
        cedula="V-22222222",
        nombre="Luis",
        apellido="Confirmado",
        stage_name="Alegria",
        email="luis@example.com",
        telefono="04120000002",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    ausente = models.Voluntario(
        user_id=ausente_user.id,
        cedula="V-33333333",
        nombre="Eva",
        apellido="Ausente",
        stage_name="Nube",
        email="eva@example.com",
        telefono="04120000004",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    no_confirmado = models.Voluntario(
        user_id=no_confirmado_user.id,
        cedula="V-44444444",
        nombre="Marta",
        apellido="Sin confirmar",
        email="marta@example.com",
        telefono="04120000005",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    institucion = models.Institucion(
        nombre_lugar="Hospital de Prueba",
        direccion="Los Teques",
        is_active=True,
    )
    db.add_all([confirmado, ausente, no_confirmado, institucion])
    db.flush()
    jornada = models.Jornada(
        fecha_hora=datetime(2026, 10, 15, 9, 0),
        lugar_id=institucion.id,
        Pasillero_id=pasillero.id,
        estado=models.EstadoJornada.PROGRAMADA,
    )
    db.add(jornada)
    db.flush()
    db.add_all(
        [
            models.JornadaAsistencia(
                jornada_id=jornada.id,
                user_id=confirmado_user.id,
                voluntario_id=confirmado.id,
                asistio=True,
            ),
            models.JornadaAsistencia(
                jornada_id=jornada.id,
                user_id=ausente_user.id,
                voluntario_id=ausente.id,
                asistio=True,
            ),
            models.JornadaAsistencia(
                jornada_id=jornada.id,
                user_id=no_confirmado_user.id,
                voluntario_id=no_confirmado.id,
                asistio=False,
                asistencia_reportada=True,
            ),
        ]
    )
    db.commit()

    assignments = client.get(
        "/api/jornadas/mis-asignaciones",
        headers=auth_headers_voluntario,
    )
    assert assignments.status_code == 200
    assert [item["id"] for item in assignments.json()] == [jornada.id]

    control = client.get(
        f"/api/jornadas/{jornada.id}/control",
        headers=auth_headers_voluntario,
    )
    assert control.status_code == 200
    assert control.json()["voluntarios_confirmados"] == [
        {
            "voluntario_id": ausente.id,
            "nombre": "Eva",
            "apellido": "Ausente",
            "cedula": "V-33333333",
            "stage_name": "Nube",
            "asistencia_reportada": None,
        },
        {
            "voluntario_id": confirmado.id,
            "nombre": "Luis",
            "apellido": "Confirmado",
            "cedula": "V-22222222",
            "stage_name": "Alegria",
            "asistencia_reportada": None,
        }
    ]
    assert client.get(
        f"/api/jornadas/{jornada.id}/control",
        headers=auth_headers_cg,
    ).status_code == 403
    assert client.patch(
        f"/api/jornadas/{jornada.id}/informe",
        headers=auth_headers_cg,
        json={"asistencia_voluntarios": []},
    ).status_code == 403

    historico = client.get(
        "/api/reportes/jornadas/historico?year=2026",
        headers=auth_headers_cg,
    )
    assert historico.status_code == 200
    detalle_jornada = next(
        item for item in historico.json()["jornadas"] if item["id"] == jornada.id
    )
    assert detalle_jornada["voluntarios_asistentes"] == []

    update = client.patch(
        f"/api/jornadas/{jornada.id}/informe",
        headers=auth_headers_voluntario,
        json={
            "pacientes_ninos": 7,
            "pacientes_adultos": 2,
            "acompanantes": 4,
            "personal_medico": 3,
            "personal_apoyo": 1,
            "pisos_visitados": 2,
            "emergencia_registrada": "Ninguna",
            "observaciones": "Visita alegre (sin incidentes).",
            "asistencia_voluntarios": [
                {"voluntario_id": confirmado.id, "asistio": True},
                {"voluntario_id": ausente.id, "asistio": False},
            ],
        },
    )
    assert update.status_code == 200
    assert update.json()["pacientes_ninos"] == 7
    assert update.json()["pisos_visitados"] == 2
    assert [
        item["asistencia_reportada"]
        for item in update.json()["voluntarios_confirmados"]
    ] == [False, True]
    assert [
        registro["jornada_id"]
        for registro in client.get(
            "/api/voluntario/historial",
            headers=_headers(confirmado_user),
        ).json()
    ] == [jornada.id]
    assert client.get(
        "/api/voluntario/historial",
        headers=_headers(ausente_user),
    ).json() == []
    assert db.query(models.JornadaAsistencia).filter_by(
        jornada_id=jornada.id,
        voluntario_id=confirmado.id,
        asistencia_reportada=True,
    ).count() == 1
    assert db.query(models.JornadaAsistencia).filter_by(
        jornada_id=jornada.id,
        voluntario_id=ausente.id,
        asistencia_reportada=False,
    ).count() == 1
    historico = client.get(
        "/api/reportes/jornadas/historico?year=2026",
        headers=auth_headers_cg,
    )
    assert historico.status_code == 200
    detalle_jornada = next(
        item for item in historico.json()["jornadas"] if item["id"] == jornada.id
    )
    assert detalle_jornada["voluntarios_asistentes"] == [
        {
            "nombre": "Luis",
            "apellido": "Confirmado",
            "cedula": "V-22222222",
        }
    ]

    export_excel = client.get(
        f"/api/reportes/jornadas/excel?jornada_id={jornada.id}",
        headers=auth_headers_voluntario,
    )
    assert export_excel.status_code == 200
    assert export_excel.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument"
    )
    workbook = load_workbook(BytesIO(export_excel.content), read_only=True)
    attendees_sheet = workbook["Voluntarios asistentes"]
    attendees = list(attendees_sheet.values)
    assert attendees[0] == (
        "ID Jornada",
        "Nombre y Apellido",
        "Cédula",
        "Nombre Clown",
    )
    assert attendees[1] == (
        jornada.id,
        "Luis Confirmado",
        "V-22222222",
        "Alegria",
    )
    assert len(attendees) == 2

    export_pdf = client.get(
        f"/api/reportes/jornadas/pdf?jornada_id={jornada.id}",
        headers=auth_headers_voluntario,
    )
    assert export_pdf.status_code == 200
    assert export_pdf.content.startswith(b"%PDF-1.4")
    assert b"Luis Confirmado" in export_pdf.content
    assert b"V-22222222" in export_pdf.content
    assert b"Alegria" in export_pdf.content
    assert b"Eva Ausente" not in export_pdf.content
    assert b"Marta Sin confirmar" not in export_pdf.content

    second_update = client.patch(
        f"/api/jornadas/{jornada.id}/informe",
        headers=auth_headers_voluntario,
        json={"observaciones": "Intento de modificar un informe cerrado."},
    )
    assert update.json()["estado"] == "realizada"
    assert second_update.status_code == 409
    assert second_update.json()["detail"] == (
        "La jornada ya no está activa para editar el informe."
    )
    assert db.query(models.Jornada).filter_by(id=jornada.id).one().estado == (
        models.EstadoJornada.COMPLETADA
    )

    assert client.get(
        "/api/reportes/jornadas/excel?year=2026",
        headers=auth_headers_voluntario,
    ).status_code == 403

    regular_user = models.User(
        email="regular@test.com",
        hashed_password="hashed",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    db.add(regular_user)
    db.commit()
    regular_headers = _headers(regular_user)
    assert client.get(
        f"/api/jornadas/{jornada.id}/control",
        headers=regular_headers,
    ).status_code == 403
    assert client.patch(
        f"/api/jornadas/{jornada.id}/informe",
        headers=regular_headers,
        json={"pacientes_ninos": 99},
    ).status_code == 403
    assert client.get(
        f"/api/reportes/jornadas/pdf?jornada_id={jornada.id}",
        headers=regular_headers,
    ).status_code == 403

    assert client.get(
        f"/api/reportes/jornadas/excel?jornada_id={jornada.id}",
        headers=auth_headers_cg,
    ).status_code == 200


def test_pasillero_report_rejects_null_metrics(client, db, auth_headers_voluntario):
    user = db.query(models.User).filter_by(email="voluntario@test.com").one()
    pasillero = models.Voluntario(
        user_id=user.id,
        cedula="V-33333333",
        nombre="Ana",
        apellido="Pasillero",
        email="ana@example.com",
        telefono="04120000003",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    institucion = models.Institucion(nombre_lugar="Centro de Prueba", is_active=True)
    db.add_all([pasillero, institucion])
    db.flush()
    jornada = models.Jornada(
        fecha_hora=datetime(2026, 10, 15, 9, 0),
        lugar_id=institucion.id,
        Pasillero_id=pasillero.id,
        estado=models.EstadoJornada.PROGRAMADA,
    )
    db.add(jornada)
    db.commit()

    response = client.patch(
        f"/api/jornadas/{jornada.id}/informe",
        headers=auth_headers_voluntario,
        json={"pacientes_ninos": None},
    )
    assert response.status_code == 422


def test_coordinator_volunteer_stats_count_confirmed_attendance_and_lead_visits(
    client, db, auth_headers_cg, auth_headers_voluntario
):
    volunteer_user = models.User(
        email="historial-voluntario@test.com",
        hashed_password="hashed",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    guest_user = models.User(
        email="historial-invitado@test.com",
        hashed_password="hashed",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    institucion = models.Institucion(
        nombre_lugar="Hospital historial",
        is_active=True,
    )
    db.add_all([volunteer_user, guest_user, institucion])
    db.flush()
    volunteer = models.Voluntario(
        user_id=volunteer_user.id,
        cedula="V-66666666",
        nombre="Ana",
        apellido="Historial",
        email="ana-historial@example.com",
        telefono="04120000006",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    guest = models.Voluntario(
        user_id=guest_user.id,
        cedula="V-77777777",
        nombre="Luis",
        apellido="Invitado",
        email="luis-historial@example.com",
        telefono="04120000007",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    db.add_all([volunteer, guest])
    db.flush()

    lead_visit = models.Jornada(
        fecha_hora=datetime(2026, 2, 10, 9, 0),
        lugar_id=institucion.id,
        Pasillero_id=volunteer.id,
        estado=models.EstadoJornada.COMPLETADA,
    )
    attended_visit = models.Jornada(
        fecha_hora=datetime(2026, 5, 10, 9, 0),
        lugar_id=institucion.id,
        estado=models.EstadoJornada.COMPLETADA,
    )
    unverified_visit = models.Jornada(
        fecha_hora=datetime(2026, 8, 10, 9, 0),
        lugar_id=institucion.id,
        estado=models.EstadoJornada.COMPLETADA,
    )
    in_progress_visit = models.Jornada(
        fecha_hora=datetime(2026, 11, 10, 9, 0),
        lugar_id=institucion.id,
        estado=models.EstadoJornada.PROGRAMADA,
    )
    db.add_all([lead_visit, attended_visit, unverified_visit, in_progress_visit])
    db.flush()
    db.add_all(
        [
            models.JornadaAsistencia(
                jornada_id=attended_visit.id,
                user_id=volunteer_user.id,
                voluntario_id=volunteer.id,
                asistio=True,
                asistencia_reportada=True,
            ),
            models.JornadaAsistencia(
                jornada_id=unverified_visit.id,
                user_id=volunteer_user.id,
                voluntario_id=volunteer.id,
                asistio=True,
                asistencia_reportada=None,
            ),
            models.JornadaAsistencia(
                jornada_id=in_progress_visit.id,
                user_id=volunteer_user.id,
                voluntario_id=volunteer.id,
                asistio=True,
                asistencia_reportada=True,
            ),
        ]
    )
    db.commit()

    response = client.get(
        f"/api/voluntarios/{volunteer.id}/estadisticas",
        headers=auth_headers_cg,
    )

    assert response.status_code == 200
    visitas = response.json()["visitas"]
    assert visitas == [
        {"fecha_hora": "2026-05-10T09:00:00", "rol": "Voluntario"},
        {"fecha_hora": "2026-02-10T09:00:00", "rol": "Pasillero"},
    ]
    assert client.get(
        f"/api/voluntarios/{volunteer.id}/estadisticas",
        headers=auth_headers_voluntario,
    ).status_code == 403


def test_pasillero_report_rejects_non_integer_floor_count(
    client, db, auth_headers_voluntario
):
    user = db.query(models.User).filter_by(email="voluntario@test.com").one()
    pasillero = models.Voluntario(
        user_id=user.id,
        cedula="V-44444444",
        nombre="Ana",
        apellido="Pasillero",
        email="ana-floors@example.com",
        telefono="04120000005",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    institucion = models.Institucion(nombre_lugar="Centro Pisos", is_active=True)
    db.add_all([pasillero, institucion])
    db.flush()
    jornada = models.Jornada(
        fecha_hora=datetime(2026, 10, 15, 9, 0),
        lugar_id=institucion.id,
        Pasillero_id=pasillero.id,
        estado=models.EstadoJornada.PROGRAMADA,
    )
    db.add(jornada)
    db.commit()

    response = client.patch(
        f"/api/jornadas/{jornada.id}/informe",
        headers=auth_headers_voluntario,
        json={"pisos_visitados": "1 y 2"},
    )
    assert response.status_code == 422
