from datetime import datetime, timedelta
from io import BytesIO

import openpyxl
from app import models
from app.security import create_access_token


def _authorization(user):
    token = create_access_token(data={"sub": user.email, "role": user.role.value})
    return {"Authorization": f"Bearer {token}"}


def test_volunteer_portal_is_served_by_backend(client):
    email_link_response = client.get("/convocatorias")
    page_response = client.get("/convocatorias.html")
    script_response = client.get("/js/convocatorias.js")

    assert email_link_response.status_code == 200
    assert "Convocatorias - Doctor Yaso" in email_link_response.text
    assert page_response.status_code == 200
    assert "Convocatorias - Doctor Yaso" in page_response.text
    assert script_response.status_code == 200


def test_volunteer_profile_is_read_only(client, db, auth_headers_voluntario):
    user = db.query(models.User).filter_by(email="voluntario@test.com").one()
    volunteer = models.Voluntario(
        user_id=user.id,
        cedula="V-12345678",
        nombre="Ana",
        apellido="Voluntaria",
        stage_name="Dra. Sonrisa",
        email="ana@example.com",
        telefono="+584120000001",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    db.add(volunteer)
    db.commit()

    profile_response = client.get(
        "/api/voluntarios/me",
        headers=auth_headers_voluntario,
    )
    assert profile_response.status_code == 200
    assert profile_response.json() == {
        "id": volunteer.id,
        "cedula": "V-12345678",
        "nombre": "Ana",
        "apellido": "Voluntaria",
        "stage_name": "Dra. Sonrisa",
        "email": "ana@example.com",
        "telefono": "+584120000001",
    }

    update_response = client.patch(
        "/api/voluntarios/me",
        headers=auth_headers_voluntario,
        json={"nombre": "Nombre cambiado"},
    )
    assert update_response.status_code == 405

    coordinator = models.User(
        email="profile-admin@test.com",
        hashed_password="hashed",
        role=models.UserRole.COORDINADOR_GENERAL,
        is_active=True,
    )
    db.add(coordinator)
    db.commit()
    assert client.get(
        "/api/voluntarios/me",
        headers=_authorization(coordinator),
    ).status_code == 403


def test_volunteer_history_only_includes_own_past_attendance(
    client, db, auth_headers_voluntario
):
    user = db.query(models.User).filter_by(email="voluntario@test.com").one()
    volunteer = models.Voluntario(
        user_id=user.id,
        cedula="V-12345678",
        nombre="Ana",
        apellido="Voluntaria",
        email="ana@example.com",
        telefono="+584120000001",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    other_user = models.User(
        email="otro-voluntario@test.com",
        hashed_password="hashed",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    institution = models.Institucion(nombre_lugar="Hospital Histórico", is_active=True)
    db.add_all([volunteer, other_user, institution])
    db.flush()

    past_journey = models.Jornada(
        fecha_hora=datetime(2024, 5, 10, 9, 30),
        lugar_id=institution.id,
        Pasillero_id=volunteer.id,
        estado=models.EstadoJornada.COMPLETADA,
    )
    assigned_journey = models.Jornada(
        fecha_hora=datetime(2025, 5, 10, 9, 30),
        lugar_id=institution.id,
        Pasillero_id=volunteer.id,
        estado=models.EstadoJornada.COMPLETADA,
    )
    older_journey = models.Jornada(
        fecha_hora=datetime(2023, 5, 10, 9, 30),
        lugar_id=institution.id,
        estado=models.EstadoJornada.COMPLETADA,
    )
    future_journey = models.Jornada(
        fecha_hora=datetime.now() + timedelta(days=30),
        lugar_id=institution.id,
        estado=models.EstadoJornada.PROGRAMADA,
    )
    unattended_journey = models.Jornada(
        fecha_hora=datetime(2022, 5, 10, 9, 30),
        lugar_id=institution.id,
        estado=models.EstadoJornada.COMPLETADA,
    )
    other_journey = models.Jornada(
        fecha_hora=datetime(2021, 5, 10, 9, 30),
        lugar_id=institution.id,
        estado=models.EstadoJornada.COMPLETADA,
    )
    db.add_all(
        [
            past_journey,
            assigned_journey,
            older_journey,
            future_journey,
            unattended_journey,
            other_journey,
        ]
    )
    db.flush()
    db.add_all(
        [
            models.JornadaAsistencia(
                jornada_id=past_journey.id,
                user_id=user.id,
                voluntario_id=volunteer.id,
                asistio=True,
                asistencia_reportada=True,
            ),
            models.JornadaAsistencia(
                jornada_id=older_journey.id,
                user_id=user.id,
                voluntario_id=volunteer.id,
                asistio=True,
                asistencia_reportada=True,
            ),
            models.JornadaAsistencia(
                jornada_id=future_journey.id,
                user_id=user.id,
                voluntario_id=volunteer.id,
                asistio=True,
                asistencia_reportada=True,
            ),
            models.JornadaAsistencia(
                jornada_id=unattended_journey.id,
                user_id=user.id,
                voluntario_id=volunteer.id,
                asistio=False,
                asistencia_reportada=False,
            ),
            models.JornadaAsistencia(
                jornada_id=other_journey.id,
                user_id=other_user.id,
                asistio=True,
                asistencia_reportada=True,
            ),
        ]
    )
    db.commit()

    response = client.get(
        "/api/voluntario/historial",
        headers=auth_headers_voluntario,
    )
    assert response.status_code == 200
    assert [row["jornada_id"] for row in response.json()] == [
        assigned_journey.id,
        past_journey.id,
        older_journey.id,
    ]
    assert [row["rol"] for row in response.json()] == [
        "Pasillero",
        "Pasillero",
        "Voluntario",
    ]
    assert len({row["jornada_id"] for row in response.json()}) == len(response.json())
    assert response.json()[1] == {
        "jornada_id": past_journey.id,
        "fecha_hora": "2024-05-10T09:30:00",
        "institucion": "Hospital Histórico",
        "rol": "Pasillero",
        "estatus": "realizada",
    }
    assert client.get("/api/voluntario/historial").status_code == 401
    coordinator = models.User(
        email="history-coordinator@test.com",
        hashed_password="hashed",
        role=models.UserRole.COORDINADOR_GENERAL,
        is_active=True,
    )
    db.add(coordinator)
    db.commit()
    assert client.get(
        "/api/voluntario/historial",
        headers=_authorization(coordinator),
    ).status_code == 403
    excel_response = client.get(
        "/api/reportes/voluntario/historial/excel",
        headers=auth_headers_voluntario,
    )
    assert excel_response.status_code == 200
    libro = openpyxl.load_workbook(BytesIO(excel_response.content), read_only=True)
    filas_exportadas = list(libro.active.iter_rows(values_only=True))
    assert filas_exportadas == [
        ("Fecha", "Institución", "Rol", "Estatus"),
        ("10/05/2025 09:30", "Hospital Histórico", "Pasillero", "realizada"),
        ("10/05/2024 09:30", "Hospital Histórico", "Pasillero", "realizada"),
        ("10/05/2023 09:30", "Hospital Histórico", "Voluntario", "realizada"),
    ]

    pdf_response = client.get(
        "/api/reportes/voluntario/historial/pdf",
        headers=auth_headers_voluntario,
    )
    assert pdf_response.status_code == 200
    assert pdf_response.headers["content-type"] == "application/pdf"
    assert pdf_response.content.startswith(b"%PDF-1.4")
    assert b"Hospital Hist" in pdf_response.content
    assert b"10/05/2024" in pdf_response.content

    for formato in ("pdf", "excel"):
        assert client.get(
            f"/api/reportes/voluntario/historial/{formato}",
        ).status_code == 401
        assert client.get(
            f"/api/reportes/voluntario/historial/{formato}",
            headers=_authorization(coordinator),
        ).status_code == 403


def test_regular_volunteer_can_confirm_calls_but_not_access_visit_controls(
    client, db, auth_headers_voluntario
):
    volunteer_user = db.query(models.User).filter_by(
        email="voluntario@test.com"
    ).one()
    volunteer = models.Voluntario(
        user_id=volunteer_user.id,
        cedula="V-12345678",
        nombre="Ana",
        apellido="Voluntaria",
        email="ana@example.com",
        telefono="+584120000001",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    lead_user = models.User(
        email="pasillero@test.com",
        hashed_password="hashed",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    db.add_all([volunteer, lead_user])
    db.flush()
    lead = models.Voluntario(
        user_id=lead_user.id,
        cedula="V-87654321",
        nombre="Luis",
        apellido="Pasillero",
        email="luis@example.com",
        telefono="+584120000002",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    institution = models.Institucion(
        nombre_lugar="Hospital de Prueba",
        direccion="Los Teques",
        is_active=True,
    )
    db.add_all([lead, institution])
    db.flush()
    now = datetime.now()
    journey = models.Jornada(
        fecha_hora=now + timedelta(days=4),
        lugar_id=institution.id,
        Pasillero_id=lead.id,
        estado=models.EstadoJornada.PROGRAMADA,
        pacientes_ninos=9,
    )
    expired_journey = models.Jornada(
        fecha_hora=now - timedelta(minutes=1),
        lugar_id=institution.id,
        Pasillero_id=lead.id,
        estado=models.EstadoJornada.PROGRAMADA,
    )
    db.add_all([journey, expired_journey])
    db.commit()

    calls = client.get(
        "/api/jornadas/activas",
        headers=auth_headers_voluntario,
    )
    assert calls.status_code == 200
    assert len(calls.json()) == 1
    assert calls.json()[0]["id"] == journey.id
    assert "pacientes_ninos" not in calls.json()[0]
    assert "voluntarios_confirmados" not in calls.json()[0]
    assert all(item["id"] != expired_journey.id for item in calls.json())

    for action in ("asistencia", "rechazar"):
        expired_response = client.post(
            f"/api/jornadas/{expired_journey.id}/{action}",
            headers=auth_headers_voluntario,
        )
        assert expired_response.status_code == 410
        assert "ya pasó" in expired_response.json()["detail"]
    assert db.query(models.JornadaAsistencia).filter_by(
        jornada_id=expired_journey.id,
        voluntario_id=volunteer.id,
    ).count() == 0

    first_confirmation = client.post(
        f"/api/jornadas/{journey.id}/asistencia",
        headers=auth_headers_voluntario,
    )
    second_confirmation = client.post(
        f"/api/jornadas/{journey.id}/asistencia",
        headers=auth_headers_voluntario,
    )
    assert first_confirmation.status_code == 200
    assert second_confirmation.status_code == 200
    assert second_confirmation.json()["confirmada"] is True
    assert db.query(models.JornadaAsistencia).filter_by(
        jornada_id=journey.id,
        voluntario_id=volunteer.id,
    ).count() == 1
    assert calls.json()[0]["rechazada"] is False

    first_rejection = client.post(
        f"/api/jornadas/{journey.id}/rechazar",
        headers=auth_headers_voluntario,
    )
    second_rejection = client.post(
        f"/api/jornadas/{journey.id}/rechazar",
        headers=auth_headers_voluntario,
    )
    assert first_rejection.status_code == 200
    assert first_rejection.json()["rechazada"] is True
    assert second_rejection.status_code == 200
    assert second_rejection.json()["rechazada"] is True
    assert db.query(models.JornadaAsistencia).filter_by(
        jornada_id=journey.id,
        voluntario_id=volunteer.id,
    ).count() == 1
    rejected_calls = client.get(
        "/api/jornadas/activas",
        headers=auth_headers_voluntario,
    )
    assert rejected_calls.json()[0]["confirmada"] is False
    assert rejected_calls.json()[0]["rechazada"] is True

    restored_confirmation = client.post(
        f"/api/jornadas/{journey.id}/asistencia",
        headers=auth_headers_voluntario,
    )
    assert restored_confirmation.status_code == 200
    restored_calls = client.get(
        "/api/jornadas/activas",
        headers=auth_headers_voluntario,
    )
    assert restored_calls.json()[0]["confirmada"] is True
    assert restored_calls.json()[0]["rechazada"] is False

    assert client.get(
        f"/api/jornadas/{journey.id}/control",
        headers=auth_headers_voluntario,
    ).status_code == 403
    assert client.get(
        f"/api/reportes/jornadas/excel?jornada_id={journey.id}",
        headers=auth_headers_voluntario,
    ).status_code == 403
    assert client.get(
        "/api/reportes/jornadas/historico",
        headers=auth_headers_voluntario,
    ).status_code == 403
    assert client.get(
        "/api/jornadas/",
        headers=auth_headers_voluntario,
    ).status_code == 403
    assert client.get(
        f"/api/voluntarios/{volunteer.id}/jornadas?mes=10&anio=2026",
        headers=auth_headers_voluntario,
    ).status_code == 403
