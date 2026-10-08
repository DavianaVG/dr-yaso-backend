import unittest
from html.parser import HTMLParser
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from fastapi_mail import MessageType
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import database, models
from app.main import app
from app.routers import auth as auth_router


class AnchorParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.extend(value for name, value in attrs if name == "href")


class AuthAndPermissionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        database.engine = self.engine
        database.SessionLocal = sessionmaker(
            bind=self.engine, autoflush=False, autocommit=False
        )
        models.Base.metadata.create_all(bind=self.engine)
        self.client = TestClient(app)

    def test_coordinador_general_can_access_voluntarios_and_voluntario_is_denied(
        self,
    ):
        register_response = self.client.post(
            "/api/auth/register",
            json={
                "email": "admin@example.com",
                "password": "Secret123",
                "role": "coordinador_general",
            },
        )
        self.assertEqual(register_response.status_code, 201)

        login_response = self.client.post(
            "/api/auth/login",
            data={
                "username": "admin@example.com",
                "password": "Secret123",
            },
        )
        self.assertEqual(login_response.status_code, 200)
        admin_token = login_response.json()["access_token"]
        self.assertTrue(admin_token)

        volunteers_response = self.client.get(
            "/api/voluntarios",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        self.assertEqual(volunteers_response.status_code, 200)

        register_volunteer_response = self.client.post(
            "/api/auth/register",
            json={
                "email": "voluntario@example.com",
                "password": "Secret123",
                "role": "voluntario",
            },
        )
        self.assertEqual(register_volunteer_response.status_code, 201)

        volunteer_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "voluntario@example.com",
                "password": "Secret123",
            },
        )
        self.assertEqual(volunteer_login.status_code, 200)
        volunteer_token = volunteer_login.json()["access_token"]

        create_volunteer_response = self.client.post(
            "/api/voluntarios",
            headers={"Authorization": f"Bearer {volunteer_token}"},
            json={
                "cedula": "V-12345678",
                "nombre": "Ana",
                "apellido": "García",
                "stage_name": "Anita",
                "email": "ana@example.com",
                "telefono": "04125556677",
                "activo": True,
            },
        )
        self.assertEqual(create_volunteer_response.status_code, 403)

    def test_create_visit_and_register_attendance(self):
        register_response = self.client.post(
            "/api/auth/register",
            json={
                "email": "coordinator@example.com",
                "password": "Secret123",
                "role": "coordinador_general",
            },
        )
        self.assertEqual(register_response.status_code, 201)

        login_response = self.client.post(
            "/api/auth/login",
            data={
                "username": "coordinator@example.com",
                "password": "Secret123",
            },
        )
        self.assertEqual(login_response.status_code, 200)
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        inst_response = self.client.post(
            "/api/instituciones/",
            headers=headers,
            json={"nombre_lugar": "Los Teques", "direccion": "Centro"},
        )
        self.assertEqual(inst_response.status_code, 201)
        lugar_id = inst_response.json()["id"]

        volunteer_create = self.client.post(
            "/api/voluntarios",
            headers=headers,
            json={
                "cedula": "V-98765432",
                "nombre": "Luis",
                "apellido": "Pérez",
                "stage_name": "Lucho",
                "email": "luis@example.com",
                "telefono": "04141234567",
                "activo": True,
            },
        )
        self.assertEqual(volunteer_create.status_code, 201)
        voluntario_id = volunteer_create.json()["id"]
        volunteer_data = volunteer_create.json()
        self.assertTrue(volunteer_data["user_id"])
        self.assertTrue(volunteer_data["temp_password"])

        jornada_response = self.client.post(
            "/api/jornadas/",
            headers=headers,
            json={
                "fecha_hora": "2026-10-10T09:00:00",
                "lugar_id": lugar_id,
                "coordinador_visita_id": voluntario_id,
                "instrucciones_convocatoria": "Entrega de insumos",
            },
        )
        self.assertEqual(jornada_response.status_code, 201)
        jornada_id = jornada_response.json()["id"]

        volunteer_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "luis@example.com",
                "password": volunteer_data["temp_password"],
            },
        )
        self.assertEqual(volunteer_login.status_code, 200)

        duplicate_volunteer = self.client.post(
            "/api/voluntarios",
            headers=headers,
            json={
                "cedula": "V-98765432",
                "nombre": "Luis",
                "apellido": "Pérez",
                "stage_name": "Lucho",
                "email": "luis@example.com",
                "telefono": "04141234567",
                "activo": True,
            },
        )
        self.assertEqual(duplicate_volunteer.status_code, 400)
        self.assertIn(
            "Ya existe un voluntario", duplicate_volunteer.json()["detail"]
        )

        updated_volunteer = self.client.put(
            f"/api/voluntarios/{voluntario_id}",
            headers=headers,
            json={
                "cedula": "V-98765432",
                "nombre": "Luis Alberto",
                "apellido": "Pérez",
                "stage_name": "Lucho",
                "email": "luis.actualizado@example.com",
                "telefono": "04141234567",
                "activo": True,
            },
        )
        self.assertEqual(updated_volunteer.status_code, 200)
        self.assertEqual(
            updated_volunteer.json()["email"], "luis.actualizado@example.com"
        )

        old_email_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "luis@example.com",
                "password": volunteer_data["temp_password"],
            },
        )
        self.assertEqual(old_email_login.status_code, 401)

        updated_email_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "luis.actualizado@example.com",
                "password": volunteer_data["temp_password"],
            },
        )
        self.assertEqual(updated_email_login.status_code, 200)

        attendance_response = self.client.post(
            f"/api/jornadas/{jornada_id}/asistencia",
            headers=headers,
            json=[
                {
                    "voluntario_id": voluntario_id,
                    "asistio": True,
                    "observaciones": "Participación confirmada",
                }
            ],
        )
        self.assertEqual(attendance_response.status_code, 200)

        monthly_visits_response = self.client.get(
            f"/api/voluntarios/{voluntario_id}/jornadas?mes=10&anio=2026",
            headers=headers,
        )
        self.assertEqual(monthly_visits_response.status_code, 200)
        self.assertEqual(
            [j["id"] for j in monthly_visits_response.json()], [jornada_id]
        )

        invalid_filter_response = self.client.get(
            f"/api/voluntarios/{voluntario_id}/jornadas?mes=10",
            headers=headers,
        )
        self.assertEqual(invalid_filter_response.status_code, 400)

        close_response = self.client.post(
            f"/api/jornadas/{jornada_id}/cerrar",
            headers=headers,
            json={
                "observaciones_cierre": "Jornada finalizada con asistencia completa."
            },
        )
        self.assertEqual(close_response.status_code, 200)
        self.assertEqual(close_response.json()["estado"], "realizada")

        delete_response = self.client.delete(
            f"/api/voluntarios/{voluntario_id}",
            headers=headers,
        )
        self.assertEqual(delete_response.status_code, 200)

        db = database.SessionLocal()
        try:
            self.assertIsNone(
                db.query(models.Voluntario)
                .filter(models.Voluntario.id == voluntario_id)
                .first()
            )
            self.assertIsNone(
                db.query(models.User)
                .filter(models.User.id == volunteer_data["user_id"])
                .first()
            )
        finally:
            db.close()

    def test_only_coordinador_general_can_manage_institutions_and_jornadas(
        self,
    ):
        cg_registration = self.client.post(
            "/api/auth/register",
            json={
                "email": "catalog-admin@example.com",
                "password": "Secret123",
                "role": "coordinador_general",
            },
        )
        self.assertEqual(cg_registration.status_code, 201)
        cg_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "catalog-admin@example.com",
                "password": "Secret123",
            },
        )
        cg_headers = {
            "Authorization": f"Bearer {cg_login.json()['access_token']}"
        }

        volunteer_registration = self.client.post(
            "/api/auth/register",
            json={
                "email": "regular-volunteer@example.com",
                "password": "Secret123",
                "role": "voluntario",
            },
        )
        self.assertEqual(volunteer_registration.status_code, 201)
        volunteer_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "regular-volunteer@example.com",
                "password": "Secret123",
            },
        )
        volunteer_headers = {
            "Authorization": f"Bearer {volunteer_login.json()['access_token']}"
        }

        institution_data = {
            "nombre_lugar": "Hospital de Prueba",
            "direccion": "Los Teques",
        }
        self.assertEqual(
            self.client.post(
                "/api/instituciones/", json=institution_data
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/api/instituciones/",
                headers=volunteer_headers,
                json=institution_data,
            ).status_code,
            403,
        )
        institution_response = self.client.post(
            "/api/instituciones/", headers=cg_headers, json=institution_data
        )
        self.assertEqual(institution_response.status_code, 201)
        institution_id = institution_response.json()["id"]
        duplicate_response = self.client.post(
            "/api/instituciones/",
            headers=cg_headers,
            json={**institution_data, "nombre_lugar": " hospital de prueba "},
        )
        self.assertEqual(duplicate_response.status_code, 409)
        self.assertEqual(
            self.client.get(
                "/api/instituciones/", headers=cg_headers
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                "/api/instituciones/", headers=volunteer_headers
            ).status_code,
            403,
        )

        linked_volunteer_response = self.client.post(
            "/api/voluntarios",
            headers=cg_headers,
            json={
                "cedula": "V-76543210",
                "nombre": "Clara",
                "apellido": "Prueba",
                "stage_name": "Risa",
                "email": "linked-cv@example.com",
                "telefono": "04125550001",
                "activo": True,
            },
        )
        self.assertEqual(linked_volunteer_response.status_code, 201)
        cv_id = linked_volunteer_response.json()["id"]

        jornada_data = {
            "fecha_hora": "2026-10-10T09:00:00",
            "lugar_id": institution_id,
            "coordinador_visita_id": cv_id,
            "instrucciones_convocatoria": "Llevar indumentaria completa.",
        }
        self.assertEqual(
            self.client.post("/api/jornadas/", json=jornada_data).status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/api/jornadas/",
                headers=volunteer_headers,
                json=jornada_data,
            ).status_code,
            403,
        )
        jornada_response = self.client.post(
            "/api/jornadas/", headers=cg_headers, json=jornada_data
        )
        self.assertEqual(jornada_response.status_code, 201)
        self.assertEqual(jornada_response.json()["estado"], "programada")
        self.assertEqual(
            jornada_response.json()["coordinador_visita_id"], cv_id
        )
        self.assertEqual(
            self.client.get("/api/jornadas/", headers=cg_headers).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(
                "/api/jornadas/", headers=volunteer_headers
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/instituciones/{institution_id}", headers=cg_headers
            ).status_code,
            409,
        )

        unused_institution = self.client.post(
            "/api/instituciones/",
            headers=cg_headers,
            json={"nombre_lugar": "Casa Hogar Libre"},
        )
        self.assertEqual(unused_institution.status_code, 201)
        self.assertEqual(
            self.client.delete(
                f"/api/instituciones/{unused_institution.json()['id']}",
                headers=cg_headers,
            ).status_code,
            200,
        )

    def test_volunteer_cedula_only_accepts_v_prefix(self):
        self.client.post(
            "/api/auth/register",
            json={
                "email": "cedula-admin@example.com",
                "password": "Secret123",
                "role": "coordinador_general",
            },
        )
        login = self.client.post(
            "/api/auth/login",
            data={
                "username": "cedula-admin@example.com",
                "password": "Secret123",
            },
        )
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        for prefix in ("E", "J"):
            with self.subTest(prefix=prefix):
                response = self.client.post(
                    "/api/voluntarios",
                    headers=headers,
                    json={
                        "cedula": f"{prefix}-12345678",
                        "nombre": "Prueba",
                        "apellido": "Prefijo",
                        "email": f"{prefix.lower()}-prefijo@example.com",
                        "telefono": (
                            "04125551111" if prefix == "E" else "04125552222"
                        ),
                        "activo": True,
                    },
                )
                self.assertEqual(response.status_code, 422)

    def test_password_recovery_and_coordinator_management(self):
        register_response = self.client.post(
            "/api/auth/register",
            json={
                "email": "admin@example.com",
                "password": "Secret123",
                "role": "coordinador_general",
            },
        )
        self.assertEqual(register_response.status_code, 201)

        login_response = self.client.post(
            "/api/auth/login",
            data={"username": "admin@example.com", "password": "Secret123"},
        )
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        create_response = self.client.post(
            "/api/coordinadores/",
            headers=headers,
            json={
                "email": "second-admin@example.com",
                "password": "Secret123",
                "nombre": "Segundo",
                "apellido": "Admin",
            },
        )
        self.assertEqual(create_response.status_code, 201)
        second_id = create_response.json()["id"]
        self.assertTrue(create_response.json()["activo"])

        deactivate_response = self.client.patch(
            f"/api/coordinadores/{second_id}",
            headers=headers,
            json={"activo": False},
        )
        self.assertEqual(deactivate_response.status_code, 200)
        self.assertFalse(deactivate_response.json()["activo"])

        last_active_response = self.client.patch(
            "/api/coordinadores/1",
            headers=headers,
            json={"activo": False},
        )
        self.assertEqual(last_active_response.status_code, 400)

        change_response = self.client.post(
            "/api/auth/change-password",
            headers=headers,
            json={
                "old_password": "Secret123",
                "new_password": "NewSecret123!",
            },
        )
        self.assertEqual(change_response.status_code, 200)

        with patch.object(auth_router, "FastMail") as fast_mail:
            fast_mail.return_value.send_message = AsyncMock()
            forgot_response = self.client.post(
                "/api/auth/forgot-password",
                json={"email": "admin@example.com"},
            )
        self.assertEqual(forgot_response.status_code, 200)
        self.assertNotIn("reset_token", forgot_response.json())
        sent_message = fast_mail.return_value.send_message.await_args.args[0]
        self.assertEqual(sent_message.subtype, MessageType.html)
        anchor_parser = AnchorParser()
        anchor_parser.feed(sent_message.body)
        reset_token = parse_qs(urlparse(anchor_parser.hrefs[0]).query)["token"][
            0
        ]
        weak_password_response = self.client.post(
            "/api/auth/reset-password",
            json={
                "token": reset_token,
                "new_password": "weakpassword",
            },
        )
        self.assertEqual(weak_password_response.status_code, 422)

        reused_password_response = self.client.post(
            "/api/auth/reset-password",
            json={
                "token": reset_token,
                "new_password": "NewSecret123!",
            },
        )
        self.assertEqual(reused_password_response.status_code, 400)
        self.assertIn(
            "no puede ser igual", reused_password_response.json()["detail"]
        )

        reset_response = self.client.post(
            "/api/auth/reset-password",
            json={
                "token": reset_token,
                "new_password": "ResetSecret123!",
            },
        )
        self.assertEqual(reset_response.status_code, 200)

        final_login_response = self.client.post(
            "/api/auth/login",
            data={
                "username": "admin@example.com",
                "password": "ResetSecret123!",
            },
        )
        self.assertEqual(final_login_response.status_code, 200)


if __name__ == "__main__":
    unittest.main()