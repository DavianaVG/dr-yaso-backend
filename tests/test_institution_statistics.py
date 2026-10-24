from datetime import datetime
from io import BytesIO

from app import models
from openpyxl import load_workbook


def test_cg_statistics_aggregate_completed_visits_and_filter_institution(
    client, db, auth_headers_cg, auth_headers_voluntario
):
    hospital = models.Institucion(
        nombre_lugar="Hospital Victorino",
        direccion="Los Teques",
        is_active=True,
    )
    home = models.Institucion(
        nombre_lugar="Casa Hogar",
        direccion="Los Teques",
        is_active=True,
    )
    db.add_all([hospital, home])
    db.flush()
    db.add_all([
        models.Jornada(
            fecha_hora=datetime(2026, 1, 10, 9),
            lugar_id=hospital.id,
            estado=models.EstadoJornada.COMPLETADA,
            pacientes_ninos=10,
            pacientes_adultos=2,
            acompanantes=4,
            personal_medico=3,
            personal_apoyo=1,
        ),
        models.Jornada(
            fecha_hora=datetime(2026, 2, 10, 9),
            lugar_id=hospital.id,
            estado=models.EstadoJornada.COMPLETADA,
            pacientes_ninos=5,
            pacientes_adultos=1,
            acompanantes=2,
            personal_medico=2,
            personal_apoyo=2,
        ),
        models.Jornada(
            fecha_hora=datetime(2026, 3, 10, 9),
            lugar_id=home.id,
            estado=models.EstadoJornada.COMPLETADA,
            pacientes_ninos=7,
            pacientes_adultos=3,
            acompanantes=6,
            personal_medico=1,
            personal_apoyo=2,
        ),
        models.Jornada(
            fecha_hora=datetime(2026, 4, 10, 9),
            lugar_id=hospital.id,
            estado=models.EstadoJornada.PROGRAMADA,
            pacientes_ninos=500,
        ),
    ])
    db.commit()

    response = client.get(
        "/api/reportes/jornadas/estadisticas",
        headers=auth_headers_cg,
    )
    assert response.status_code == 200
    result = response.json()
    assert result["resumen"] == {
        "jornadas_realizadas": 3,
        "pacientes_ninos": 22,
        "pacientes_adultos": 6,
        "acompanantes": 12,
        "personal_medico": 6,
        "personal_apoyo": 5,
        "personas_impactadas": 51,
    }
    hospital_result = next(
        item for item in result["instituciones"]
        if item["institucion_id"] == hospital.id
    )
    assert hospital_result["jornadas_realizadas"] == 2
    assert hospital_result["personas_impactadas"] == 32

    filtered_response = client.get(
        f"/api/reportes/jornadas/estadisticas?institucion_id={home.id}",
        headers=auth_headers_cg,
    )
    assert filtered_response.status_code == 200
    filtered = filtered_response.json()
    assert filtered["institucion_id"] == home.id
    assert filtered["resumen"]["jornadas_realizadas"] == 1
    assert filtered["resumen"]["pacientes_ninos"] == 7
    assert filtered["resumen"]["personas_impactadas"] == 19
    assert len(filtered["instituciones"]) == 2

    assert client.get(
        "/api/reportes/jornadas/estadisticas",
        headers=auth_headers_voluntario,
    ).status_code == 403
    assert client.get(
        "/api/reportes/jornadas/estadisticas",
    ).status_code == 401
    assert client.get(
        "/api/reportes/jornadas/estadisticas?institucion_id=9999",
        headers=auth_headers_cg,
    ).status_code == 404


def test_cg_can_export_institution_statistics_as_excel_and_pdf(
    client, db, auth_headers_cg, auth_headers_voluntario
):
    institution = models.Institucion(
        nombre_lugar="Hospital Victorino",
        direccion="Los Teques",
        is_active=True,
    )
    db.add(institution)
    db.flush()
    db.add(models.Jornada(
        fecha_hora=datetime(2026, 1, 10, 9),
        lugar_id=institution.id,
        estado=models.EstadoJornada.COMPLETADA,
        pacientes_ninos=8,
        pacientes_adultos=2,
        acompanantes=3,
        personal_medico=1,
        personal_apoyo=1,
    ))
    db.commit()

    excel_response = client.get(
        f"/api/reportes/jornadas/estadisticas/excel?institucion_id={institution.id}",
        headers=auth_headers_cg,
    )
    assert excel_response.status_code == 200
    assert excel_response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    workbook = load_workbook(BytesIO(excel_response.content), read_only=True)
    assert workbook.sheetnames == ["Resumen", "Por institución"]
    assert list(workbook["Resumen"].values)[1] == ("Jornadas realizadas", 1)
    assert list(workbook["Por institución"].values)[2][0] == "Hospital Victorino"

    pdf_response = client.get(
        f"/api/reportes/jornadas/estadisticas/pdf?institucion_id={institution.id}",
        headers=auth_headers_cg,
    )
    assert pdf_response.status_code == 200
    assert pdf_response.headers["content-type"] == "application/pdf"
    assert pdf_response.content.startswith(b"%PDF-1.4")

    assert client.get(
        "/api/reportes/jornadas/estadisticas/excel",
        headers=auth_headers_voluntario,
    ).status_code == 403
    assert client.get(
        "/api/reportes/jornadas/estadisticas/pdf",
    ).status_code == 401
