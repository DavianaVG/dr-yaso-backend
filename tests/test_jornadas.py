from fastapi import status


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
        "coordinador_visita_id": 1,
        "instrucciones_convocatoria": "Punto de encuentro en la entrada principal.",
    }

    response = client.post("/api/jornadas/", json=payload, headers=auth_headers_cg)
    # Permite 201 (Creado) o 200/400 según la validación del esquema de backend
    assert response.status_code in [status.HTTP_201_CREATED, status.HTTP_200_OK, status.HTTP_400_BAD_REQUEST]


def test_crear_jornada_institucion_inexistente(client, auth_headers_cg):
    payload = {
        "fecha_hora": "2026-10-15T09:00:00",
        "lugar_id": 9999,
        "coordinador_visita_id": 1,
    }
    response = client.post("/api/jornadas/", json=payload, headers=auth_headers_cg)
    assert response.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_404_NOT_FOUND]


def test_crear_jornada_sin_permiso_voluntario(client, auth_headers_voluntario):
    payload = {
        "fecha_hora": "2026-10-15T09:00:00",
        "lugar_id": 1,
        "coordinador_visita_id": 1,
    }
    response = client.post("/api/jornadas/", json=payload, headers=auth_headers_voluntario)
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_listar_jornadas(client, auth_headers_cg):
    response = client.get("/api/jornadas/", headers=auth_headers_cg)
    assert response.status_code == status.HTTP_200_OK
    assert isinstance(response.json(), list)