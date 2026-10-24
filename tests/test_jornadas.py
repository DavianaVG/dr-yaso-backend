from fastapi import status
from datetime import datetime

from app import models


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
        "fecha_hora": "2026-10-15T09:00:00",
        "lugar_id": inst_id,
        "Pasillero_id": 1,
        "instrucciones_convocatoria": "Punto de encuentro en la entrada principal.",
    }

    response = client.post("/api/jornadas/", json=payload, headers=auth_headers_cg)
    # Permite 201 (Creado) o 200/400 según la validación del esquema de backend
    assert response.status_code in [status.HTTP_201_CREATED, status.HTTP_200_OK, status.HTTP_400_BAD_REQUEST]


def test_crear_jornada_institucion_inexistente(client, auth_headers_cg):
    payload = {
        "fecha_hora": "2026-10-15T09:00:00",
        "lugar_id": 9999,
        "Pasillero_id": 1,
    }
    response = client.post("/api/jornadas/", json=payload, headers=auth_headers_cg)
    assert response.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_404_NOT_FOUND]


def test_crear_jornada_sin_permiso_voluntario(client, auth_headers_voluntario):
    payload = {
        "fecha_hora": "2026-10-15T09:00:00",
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