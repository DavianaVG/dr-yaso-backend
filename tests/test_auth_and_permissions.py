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
        database.SessionLocal = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        models.Base.metadata.create_all(bind=self.engine)
        self.client = TestClient(app)

    def test_coordinador_general_can_access_voluntarios_and_voluntario_is_denied(self):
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

        visit_response = self.client.post(
            "/api/visits/",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "title": "Visita comunitaria",
                "location": "Los Teques",
                "scheduled_at": "2026-10-10T09:00:00",
                "description": "Entrega de insumos",
            },
        )
        self.assertEqual(visit_response.status_code, 201)
        visit_id = visit_response.json()["id"]

        volunteer_create = self.client.post(
            "/api/voluntarios",
            headers={"Authorization": f"Bearer {token}"},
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
            headers={"Authorization": f"Bearer {token}"},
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
        self.assertIn("Ya existe un voluntario", duplicate_volunteer.json()["detail"])

        attendance_response = self.client.post(
            f"/api/visits/{visit_id}/attendance",
            headers={"Authorization": f"Bearer {token}"},
            json=[
                {
                    "voluntario_id": voluntario_id,
                    "status": "presente",
                    "notes": "Participación confirmada",
                }
            ],
        )
        self.assertEqual(attendance_response.status_code, 200)
        self.assertEqual(attendance_response.json()[0]["visit_id"], visit_id)
        self.assertEqual(attendance_response.json()[0]["voluntario_id"], voluntario_id)

        monthly_visits_response = self.client.get(
            f"/api/voluntarios/{voluntario_id}/visitas?mes=10&a%C3%B1o=2026",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(monthly_visits_response.status_code, 200)
        self.assertEqual([visit["id"] for visit in monthly_visits_response.json()], [visit_id])

        invalid_filter_response = self.client.get(
            f"/api/voluntarios/{voluntario_id}/visitas?mes=10",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(invalid_filter_response.status_code, 400)

        update_response = self.client.patch(
            f"/api/visits/{visit_id}",
            headers={"Authorization": f"Bearer {token}"},
            json={"status": "completada"},
        )
        self.assertEqual(update_response.status_code, 200)
        self.assertEqual(update_response.json()["status"], "completada")

        close_response = self.client.post(
            f"/api/visits/{visit_id}/close",
            headers={"Authorization": f"Bearer {token}"},
            json={"closing_notes": "Jornada finalizada con asistencia completa."},
        )
        self.assertEqual(close_response.status_code, 200)
        self.assertEqual(close_response.json()["status"], "completada")
        self.assertIn("Jornada finalizada", close_response.json()["closing_notes"])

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
            json={"old_password": "Secret123", "new_password": "NewSecret123!"},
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
        reset_token = parse_qs(urlparse(anchor_parser.hrefs[0]).query)["token"][0]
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
        self.assertIn("no puede ser igual", reused_password_response.json()["detail"])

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
            data={"username": "admin@example.com", "password": "ResetSecret123!"},
        )
        self.assertEqual(final_login_response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
