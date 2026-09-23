import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import database, models
from app.main import app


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


if __name__ == "__main__":
    unittest.main()
