import unittest
import time
from datetime import datetime, timedelta
from html.parser import HTMLParser
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from fastapi_mail import MessageType
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import database, models
from app.email_service import EmailDeliveryError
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

    def test_email_verification_url_uses_app_url(self):
        with patch.dict(
            "os.environ",
            {
                "APP_URL": "https://yaso.example.org/",
                "BACKEND_URL": "http://127.0.0.1:8000",
            },
        ):
            confirmation_url = auth_router.crear_url_confirmacion_correo("test-token")

        self.assertEqual(
            confirmation_url,
            "https://yaso.example.org/index.html?action=login&token=test-token",
        )

    def test_coordinator_can_reactivate_volunteer_without_linked_account(self):
        coordinator = self.client.post(
            "/api/auth/register",
            json={
                "email": "reactivation-admin@example.com",
                "password": "Secret123",
                "role": "coordinador_general",
            },
        )
        self.assertEqual(coordinator.status_code, 201)
        login = self.client.post(
            "/api/auth/login",
            data={
                "username": "reactivation-admin@example.com",
                "password": "Secret123",
            },
        )
        self.assertEqual(login.status_code, 200)
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        db = database.SessionLocal()
        try:
            volunteer = models.Voluntario(
                cedula="V-87654321",
                nombre="Voluntario",
                apellido="Reactivado",
                email="reactivated@example.com",
                telefono="+584141234567",
                activo=True,
                estatus_operativo=models.EstatusOperativo.INACTIVO,
            )
            db.add(volunteer)
            db.commit()
            volunteer_id = volunteer.id
        finally:
            db.close()

        response = self.client.put(
            f"/api/voluntarios/{volunteer_id}",
            headers=headers,
            json={
                "cedula": "V-87654321",
                "nombre": "Voluntario",
                "apellido": "Reactivado",
                "email": "reactivated@example.com",
                "telefono": "+584141234567",
                "activo": True,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["activo"])
        self.assertEqual(response.json()["estatus_operativo"], "Activo")

    def test_changing_email_of_unlinked_active_volunteer_requires_activation(self):
        coordinator = self.client.post(
            "/api/auth/register",
            json={
                "email": "email-change-admin@example.com",
                "password": "Secret123",
                "role": "coordinador_general",
            },
        )
        self.assertEqual(coordinator.status_code, 201)
        login = self.client.post(
            "/api/auth/login",
            data={
                "username": "email-change-admin@example.com",
                "password": "Secret123",
            },
        )
        self.assertEqual(login.status_code, 200)
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        db = database.SessionLocal()
        try:
            volunteer = models.Voluntario(
                cedula="V-87654322",
                nombre="Voluntaria",
                apellido="Sin Cuenta",
                email="old-address@example.com",
                telefono="+584141234568",
                activo=True,
                estatus_operativo=models.EstatusOperativo.ACTIVO,
            )
            db.add(volunteer)
            db.commit()
            volunteer_id = volunteer.id
        finally:
            db.close()

        with patch("app.email_service.enviar_correo_verificacion") as send_email:
            response = self.client.put(
                f"/api/voluntarios/{volunteer_id}",
                headers=headers,
                json={
                    "cedula": "V-87654322",
                    "nombre": "Voluntaria",
                    "apellido": "Sin Cuenta",
                    "email": "new-address@example.com",
                    "telefono": "+584141234568",
                    "activo": True,
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["estatus_operativo"], "Pendiente")
        self.assertIsNotNone(response.json()["user_id"])
        send_email.assert_called_once()
        self.assertTrue(send_email.call_args.kwargs["establecer_contrasena"])
        setup_url = send_email.call_args.kwargs["url_confirmacion"]
        activation = self.establecer_contrasena_con_enlace(
            setup_url,
            "NewPassword123!",
        )
        self.assertEqual(activation.status_code, 200)

        db = database.SessionLocal()
        try:
            volunteer = db.query(models.Voluntario).filter_by(
                id=volunteer_id
            ).one()
            account = db.query(models.User).filter_by(
                email="new-address@example.com"
            ).one()
            self.assertTrue(account.is_active)
            self.assertEqual(
                volunteer.estatus_operativo,
                models.EstatusOperativo.ACTIVO,
            )
        finally:
            db.close()

    def confirmar_correo_con_sesion(
        self,
        email: str,
        password: str,
        verification_token: str,
    ):
        redirect = self.client.get(
            "/api/auth/confirmar-correo",
            params={"token": verification_token},
            follow_redirects=False,
        )
        self.assertEqual(redirect.status_code, 303)
        self.assertIn(
            verification_token,
            parse_qs(urlparse(redirect.headers["location"]).query)["token"][0],
        )
        return self.client.post(
            "/api/auth/login",
            data={
                "username": email,
                "password": password,
                "verification_token": verification_token,
            },
        )

    def establecer_contrasena_con_enlace(
        self,
        verification_url: str,
        password: str,
    ):
        parsed_url = urlparse(verification_url)
        verification_token = parse_qs(parsed_url.query)["token"][0]
        self.assertEqual(parsed_url.path, "/index.html")
        self.assertEqual(parse_qs(parsed_url.query)["action"][0], "set-password")
        return self.client.post(
            "/api/auth/establecer-contrasena",
            json={"token": verification_token, "new_password": password},
        )

    def test_password_recovery_does_not_create_users_for_unknown_emails(self):
        with patch.object(auth_router, "FastMail") as fast_mail:
            response = self.client.post(
                "/api/auth/recuperar-contrasena",
                json={"email": "unknown@example.com"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["message"],
            "Si el correo existe en nuestro sistema, recibirás un enlace de recuperación.",
        )
        fast_mail.assert_not_called()

        db = database.SessionLocal()
        try:
            self.assertEqual(db.query(models.User).count(), 0)
            self.assertEqual(db.query(models.Voluntario).count(), 0)
        finally:
            db.close()

    def test_email_confirmation_rejects_invalid_and_expired_tokens(self):
        with patch("app.email_service.enviar_correo_verificacion") as send_email:
            registration = self.client.post(
                "/api/auth/register",
                json={
                    "email": "expired-volunteer@example.com",
                    "password": "Secret123",
                    "role": "voluntario",
                },
            )
        self.assertEqual(registration.status_code, 201)
        invalid_confirmation = self.client.post(
            "/api/auth/login",
            data={
                "username": "expired-volunteer@example.com",
                "password": "Secret123",
                "verification_token": "not-a-valid-token",
            },
        )
        self.assertEqual(invalid_confirmation.status_code, 400)

        expired_token = auth_router.jwt.encode(
            {
                "sub": str(registration.json()["id"]),
                "email": "expired-volunteer@example.com",
                "type": "email_verification",
                "exp": int(time.time()) - 1,
            },
            auth_router.SECRET_KEY,
            algorithm=auth_router.ALGORITHM,
        )
        expired_confirmation = self.client.post(
            "/api/auth/login",
            data={
                "username": "expired-volunteer@example.com",
                "password": "Secret123",
                "verification_token": expired_token,
            },
        )
        self.assertEqual(expired_confirmation.status_code, 400)
        self.assertIn("ha expirado", expired_confirmation.json()["detail"])
        self.assertTrue(send_email.called)
        db = database.SessionLocal()
        try:
            user = db.query(models.User).filter_by(
                email="expired-volunteer@example.com"
            ).one()
            self.assertFalse(user.is_active)
        finally:
            db.close()

    def test_email_confirmation_requires_the_token_owner_credentials(self):
        with patch("app.email_service.enviar_correo_verificacion") as send_email:
            registration = self.client.post(
                "/api/auth/register",
                json={
                    "email": "recipient@example.org",
                    "password": "Recipient123",
                    "role": "voluntario",
                },
            )
        self.assertEqual(registration.status_code, 201)
        verification_url = send_email.call_args.kwargs["url_confirmacion"]
        verification_token = parse_qs(urlparse(verification_url).query)["token"][0]

        coordinator = self.client.post(
            "/api/auth/register",
            json={
                "email": "sender@example.org",
                "password": "Sender123",
                "role": "coordinador_general",
            },
        )
        self.assertEqual(coordinator.status_code, 201)

        link_response = self.client.get(
            "/api/auth/confirmar-correo",
            params={"token": verification_token},
            follow_redirects=False,
        )
        self.assertEqual(link_response.status_code, 303)
        db = database.SessionLocal()
        try:
            user = db.query(models.User).filter_by(
                email="recipient@example.org"
            ).one()
            self.assertFalse(user.is_active)
            volunteer = db.query(models.Voluntario).filter_by(
                user_id=user.id
            ).one_or_none()
            self.assertIsNone(volunteer)
        finally:
            db.close()

        wrong_owner = self.client.post(
            "/api/auth/login",
            data={
                "username": "sender@example.org",
                "password": "Sender123",
                "verification_token": verification_token,
            },
        )
        self.assertEqual(wrong_owner.status_code, 403)
        self.assertEqual(
            wrong_owner.json()["detail"],
            "No tienes permisos para confirmar esta cuenta.",
        )

        correct_owner = self.confirmar_correo_con_sesion(
            "recipient@example.org",
            "Recipient123",
            verification_token,
        )
        self.assertEqual(correct_owner.status_code, 200)
        db = database.SessionLocal()
        try:
            user = db.query(models.User).filter_by(
                email="recipient@example.org"
            ).one()
            self.assertTrue(user.is_active)
            self.assertTrue(
                user.email_verification_token_id.startswith("used:")
            )
        finally:
            db.close()

    def test_coordinator_can_resend_password_setup_link_for_pending_volunteer(self):
        coordinator = self.client.post(
            "/api/auth/register",
            json={
                "email": "resend-admin@example.org",
                "password": "Coordinator123!",
                "role": "coordinador_general",
            },
        )
        self.assertEqual(coordinator.status_code, 201)
        coordinator_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "resend-admin@example.org",
                "password": "Coordinator123!",
            },
        )
        headers = {
            "Authorization": f"Bearer {coordinator_login.json()['access_token']}"
        }

        with (
            patch.dict("os.environ", {"APP_URL": "https://yaso.example.org"}),
            patch("app.email_service.enviar_correo_verificacion") as send_email,
        ):
            volunteer = self.client.post(
                "/api/voluntarios",
                headers=headers,
                json={
                    "cedula": "V-12345678",
                    "nombre": "Daviana",
                    "apellido": "Vargas",
                    "email": "daviana-resend@example.org",
                    "telefono": "04125556677",
                    "activo": True,
                },
            )
        self.assertEqual(volunteer.status_code, 201)
        self.assertFalse(volunteer.json()["cuenta_asociada_a_coordinador"])

        with (
            patch.dict("os.environ", {"APP_URL": "https://yaso.example.org"}),
            patch(
                "app.email_service.enviar_correo_verificacion",
                side_effect=EmailDeliveryError("SMTP authentication failed"),
            ),
        ):
            failed_creation = self.client.post(
                "/api/voluntarios",
                headers=headers,
                json={
                    "cedula": "V-87654321",
                    "nombre": "Prueba",
                    "apellido": "Correo",
                    "email": "daviana-mail-failure@example.org",
                    "telefono": "04125556678",
                    "activo": True,
                },
            )
        self.assertEqual(failed_creation.status_code, 502)
        self.assertIn("El voluntario quedó registrado", failed_creation.json()["detail"])
        listed_volunteers = self.client.get("/api/voluntarios", headers=headers)
        self.assertIn(
            "daviana-mail-failure@example.org",
            {item["email"] for item in listed_volunteers.json()},
        )

        previous_token = parse_qs(
            urlparse(send_email.call_args.kwargs["url_confirmacion"]).query
        )["token"][0]
        previous_token_id = auth_router.decodificar_token_establecer_contrasena(
            previous_token
        )[2]

        resend_url = (
            f"/api/voluntarios/{volunteer.json()['id']}"
            "/reenviar-enlace-contrasena"
        )
        self.assertEqual(self.client.post(resend_url).status_code, 401)

        with patch(
            "app.email_service.enviar_correo_verificacion",
            side_effect=EmailDeliveryError("SMTP authentication failed"),
        ):
            failed_resend = self.client.post(resend_url, headers=headers)
        self.assertEqual(failed_resend.status_code, 502)
        self.assertIn("No se pudo confirmar el envío", failed_resend.json()["detail"])
        db = database.SessionLocal()
        try:
            user = db.query(models.User).filter_by(
                email="daviana-resend@example.org"
            ).one()
            self.assertEqual(user.email_verification_token_id, previous_token_id)
        finally:
            db.close()

        with (
            patch.dict("os.environ", {"APP_URL": "https://yaso.example.org"}),
            patch("app.email_service.enviar_correo_verificacion") as resent_email,
        ):
            resent = self.client.post(resend_url, headers=headers)
        self.assertEqual(resent.status_code, 200)
        self.assertEqual(
            resent.json()["message"],
            "Se envió un nuevo enlace para crear la contraseña.",
        )
        self.assertTrue(resent_email.call_args.kwargs["establecer_contrasena"])
        current_url = resent_email.call_args.kwargs["url_confirmacion"]
        self.assertEqual(urlparse(current_url).netloc, "yaso.example.org")
        self.assertNotIn("localhost", current_url)
        self.assertNotIn("127.0.0.1", current_url)
        self.assertEqual(urlparse(current_url).path, "/index.html")
        self.assertEqual(
            parse_qs(urlparse(current_url).query)["action"][0],
            "set-password",
        )
        current_token = parse_qs(urlparse(current_url).query)["token"][0]
        self.assertNotEqual(previous_token, current_token)

        self.assertEqual(
            self.client.post(
                "/api/auth/establecer-contrasena",
                json={
                    "token": previous_token,
                    "new_password": "OldLink123!",
                },
            ).status_code,
            400,
        )
        self.assertEqual(
            self.establecer_contrasena_con_enlace(
                current_url,
                "NewPassword123!",
            ).status_code,
            200,
        )
        volunteer_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "DAViana-resend@EXAMPLE.ORG",
                "password": "NewPassword123!",
            },
        )
        self.assertEqual(volunteer_login.status_code, 200)
        self.assertEqual(
            self.client.post(resend_url, headers=headers).status_code,
            404,
        )

    def test_new_volunteer_profile_reports_existing_coordinator_account_link(self):
        coordinator = self.client.post(
            "/api/auth/register",
            json={
                "email": "linked-cg@example.org",
                "password": "Coordinator123!",
                "role": "coordinador_general",
            },
        )
        self.assertEqual(coordinator.status_code, 201)
        login = self.client.post(
            "/api/auth/login",
            data={
                "username": "linked-cg@example.org",
                "password": "Coordinator123!",
            },
        )
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        with patch("app.email_service.enviar_correo_verificacion") as send_email:
            volunteer = self.client.post(
                "/api/voluntarios",
                headers=headers,
                json={
                    "cedula": "V-99887766",
                    "nombre": "Coordinador",
                    "apellido": "Vinculado",
                    "email": "linked-cg@example.org",
                    "telefono": "04125559988",
                    "activo": True,
                },
            )

        self.assertEqual(volunteer.status_code, 201)
        self.assertTrue(volunteer.json()["cuenta_asociada_a_coordinador"])
        self.assertEqual(volunteer.json()["estatus_operativo"], "Activo")
        send_email.assert_not_called()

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

        with patch("app.email_service.enviar_correo_verificacion") as email_verification:
            register_volunteer_response = self.client.post(
                "/api/auth/register",
                json={
                    "email": "voluntario@example.com",
                    "password": "Secret123",
                    "role": "voluntario",
                },
            )
        self.assertEqual(register_volunteer_response.status_code, 201)
        verification_url = email_verification.call_args.kwargs["url_confirmacion"]
        verification_token = parse_qs(urlparse(verification_url).query)["token"][0]
        pending_login = self.client.post(
            "/api/auth/login",
            data={"username": "voluntario@example.com", "password": "Secret123"},
        )
        self.assertEqual(pending_login.status_code, 400)
        self.assertIn("Confirma tu correo", pending_login.json()["detail"])
        volunteer_login = self.confirmar_correo_con_sesion(
            "voluntario@example.com",
            "Secret123",
            verification_token,
        )
        self.assertEqual(volunteer_login.status_code, 200)
        self.assertTrue(volunteer_login.json()["access_token"])
        replayed_token = self.client.post(
            "/api/auth/login",
            data={
                "username": "voluntario@example.com",
                "password": "Secret123",
                "verification_token": verification_token,
            },
        )
        self.assertEqual(replayed_token.status_code, 400)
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

        with patch("app.email_service.enviar_correo_verificacion") as email_verification:
            volunteer_create = self.client.post(
                "/api/voluntarios",
                headers=headers,
                json={
                    "cedula": "V-98765432",
                    "nombre": "Luis",
                    "apellido": "Pérez",
                    "stage_name": "Lucho",
                    "email": "luis@doctoryaso.org",
                    "telefono": "04141234567",
                    "activo": True,
                },
            )
        self.assertEqual(volunteer_create.status_code, 201)
        voluntario_id = volunteer_create.json()["id"]
        volunteer_data = volunteer_create.json()
        self.assertTrue(volunteer_data["user_id"])
        self.assertNotIn("temp_password", volunteer_data)
        self.assertEqual(volunteer_data["estatus_operativo"], "Pendiente")
        pending_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "luis@doctoryaso.org",
                "password": "InitialVol123!",
            },
        )
        self.assertEqual(pending_login.status_code, 401)
        verification_url = email_verification.call_args.kwargs["url_confirmacion"]
        verification_token = parse_qs(urlparse(verification_url).query)["token"][0]
        self.assertTrue(email_verification.call_args.kwargs["establecer_contrasena"])
        invalid_password = self.establecer_contrasena_con_enlace(
            verification_url,
            "123456",
        )
        self.assertEqual(invalid_password.status_code, 422)
        self.assertIn(
            "al menos 8 caracteres",
            " ".join(error["msg"] for error in invalid_password.json()["detail"]),
        )
        confirmation = self.establecer_contrasena_con_enlace(
            verification_url,
            "InitialVol123!",
        )
        self.assertEqual(confirmation.status_code, 200)
        self.assertEqual(
            confirmation.json()["message"],
            "Contraseña establecida y cuenta activada.",
        )
        replayed_initial_password = self.establecer_contrasena_con_enlace(
            verification_url,
            "OtherPass123!",
        )
        self.assertEqual(replayed_initial_password.status_code, 400)
        volunteer_password = "InitialVol123!"

        with patch("app.email_service.enviar_correo_verificacion"):
            pending_create = self.client.post(
                "/api/voluntarios",
                headers=headers,
                json={
                    "cedula": "V-12345679",
                    "nombre": "Pedro",
                    "apellido": "Pendiente",
                    "email": "pedro@doctoryaso.org",
                    "telefono": "04141234568",
                    "activo": True,
                },
            )
        self.assertEqual(pending_create.status_code, 201)
        self.assertEqual(pending_create.json()["estatus_operativo"], "Pendiente")

        test_db = database.SessionLocal()
        try:
            test_db.add_all(
                [
                    models.Voluntario(
                        cedula="V-22223333",
                        nombre="Correo",
                        apellido="Ficticio",
                        email="user@example.com",
                        telefono="+584120000099",
                        activo=True,
                        estatus_operativo=models.EstatusOperativo.ACTIVO,
                    ),
                    models.Voluntario(
                        cedula="V-22224444",
                        nombre="Correo",
                        apellido="Invalido",
                        email="invalid-email",
                        telefono="+584120000098",
                        activo=True,
                        estatus_operativo=models.EstatusOperativo.ACTIVO,
                    ),
                ]
            )
            test_db.commit()
        finally:
            test_db.close()

        with patch(
            "app.email_service.enviar_alerta_jornada", new_callable=AsyncMock
        ) as alerta:
            jornada_response = self.client.post(
                "/api/jornadas/",
                headers=headers,
                json={
                    "fecha_hora": (datetime.now() + timedelta(days=4)).isoformat(),
                    "lugar_id": lugar_id,
                    "Pasillero_id": voluntario_id,
                    "instrucciones_convocatoria": "Entrega de insumos",
                },
            )
        self.assertEqual(jornada_response.status_code, 201)
        alerta.assert_awaited_once()
        self.assertEqual(
            alerta.await_args.kwargs["destinatarios"], ["luis@doctoryaso.org"]
        )
        roster = self.client.get("/api/voluntarios", headers=headers)
        self.assertEqual(roster.status_code, 200)
        self.assertEqual(
            [volunteer["email"] for volunteer in roster.json()],
            [
                "luis@doctoryaso.org",
                "pedro@doctoryaso.org",
            ],
        )
        self.assertEqual(
            next(
                volunteer["estatus_operativo"]
                for volunteer in roster.json()
                if volunteer["email"] == "pedro@doctoryaso.org"
            ),
            "Pendiente",
        )
        self.assertEqual(jornada_response.json()["estado"], "programada")
        self.assertEqual(
            jornada_response.json()["instrucciones"], "Entrega de insumos"
        )
        jornada_id = jornada_response.json()["id"]

        volunteer_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "luis@doctoryaso.org",
                "password": volunteer_password,
            },
        )
        self.assertEqual(volunteer_login.status_code, 200)

        preserved_email_update = self.client.put(
            f"/api/voluntarios/{voluntario_id}",
            headers=headers,
            json={
                "cedula": "V-98765432",
                "nombre": "Luis",
                "apellido": "Pérez",
                "stage_name": "Lucho",
                "email": "luis@doctoryaso.org",
                "telefono": "04141234567",
                "activo": True,
            },
        )
        self.assertEqual(preserved_email_update.status_code, 200)
        self.assertEqual(
            preserved_email_update.json()["email"], "luis@doctoryaso.org"
        )

        duplicate_email_create = self.client.post(
            "/api/voluntarios",
            headers=headers,
            json={
                "cedula": "V-98765433",
                "nombre": "Luis",
                "apellido": "Otro",
                "email": "luis@doctoryaso.org",
                "telefono": "04141234569",
                "activo": True,
            },
        )
        self.assertEqual(duplicate_email_create.status_code, 400)

        duplicate_volunteer = self.client.post(
            "/api/voluntarios",
            headers=headers,
            json={
                "cedula": "V-98765432",
                "nombre": "Luis",
                "apellido": "Pérez",
                "stage_name": "Lucho",
                "email": "luis.actualizado@doctoryaso.org",
                "telefono": "04141234567",
                "activo": True,
            },
        )
        self.assertEqual(duplicate_volunteer.status_code, 400)
        self.assertIn(
            "Ya existe un voluntario", duplicate_volunteer.json()["detail"]
        )

        with patch("app.email_service.enviar_correo_verificacion") as updated_email_verification:
            updated_volunteer = self.client.put(
                f"/api/voluntarios/{voluntario_id}",
                headers=headers,
                json={
                    "cedula": "V-98765432",
                    "nombre": "Luis Alberto",
                    "apellido": "Pérez",
                    "stage_name": "Lucho",
                    "email": "luis.actualizado@doctoryaso.org",
                    "telefono": "04141234567",
                    "activo": True,
                },
            )
        self.assertEqual(updated_volunteer.status_code, 200)
        self.assertEqual(
            updated_volunteer.json()["email"], "luis.actualizado@doctoryaso.org"
        )
        self.assertEqual(updated_volunteer.json()["estatus_operativo"], "Pendiente")

        old_email_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "luis@doctoryaso.org",
                "password": volunteer_password,
            },
        )
        self.assertEqual(old_email_login.status_code, 401)

        updated_email_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "luis.actualizado@doctoryaso.org",
                "password": volunteer_password,
            },
        )
        self.assertEqual(updated_email_login.status_code, 400)
        updated_verification_url = updated_email_verification.call_args.kwargs[
            "url_confirmacion"
        ]
        updated_verification_token = parse_qs(
            urlparse(updated_verification_url).query
        )["token"][0]
        old_token_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "luis.actualizado@doctoryaso.org",
                "password": volunteer_password,
                "verification_token": verification_token,
            },
        )
        self.assertEqual(old_token_login.status_code, 400)
        self.assertEqual(
            self.confirmar_correo_con_sesion(
                "luis.actualizado@doctoryaso.org",
                volunteer_password,
                updated_verification_token,
            ).status_code,
            200,
        )
        updated_email_login = self.client.post(
            "/api/auth/login",
            data={
                "username": "luis.actualizado@doctoryaso.org",
                "password": volunteer_password,
            },
        )
        self.assertEqual(updated_email_login.status_code, 200)
        volunteer_headers = {
            "Authorization": f"Bearer {updated_email_login.json()['access_token']}"
        }

        convocatorias_response = self.client.get(
            "/api/jornadas/activas",
            headers=volunteer_headers,
        )
        self.assertEqual(convocatorias_response.status_code, 200)
        self.assertEqual(len(convocatorias_response.json()), 1)
        self.assertFalse(convocatorias_response.json()[0]["confirmada"])
        self.assertEqual(
            convocatorias_response.json()[0]["nombre_institucion"], "Los Teques"
        )

        attendance_response = self.client.post(
            f"/api/jornadas/{jornada_id}/asistencia",
            headers=volunteer_headers,
        )
        self.assertEqual(attendance_response.status_code, 200)
        self.assertTrue(attendance_response.json()["confirmada"])
        confirmed_calls = self.client.get(
            "/api/jornadas/activas",
            headers=volunteer_headers,
        )
        self.assertTrue(confirmed_calls.json()[0]["confirmada"])
        duplicate_attendance = self.client.post(
            f"/api/jornadas/{jornada_id}/asistencia",
            headers=volunteer_headers,
        )
        self.assertEqual(duplicate_attendance.status_code, 200)
        self.assertIn("ya estaba confirmada", duplicate_attendance.json()["message"])
        self.assertEqual(
            self.client.post(
                f"/api/jornadas/{jornada_id}/asistencia",
                headers=headers,
            ).status_code,
            403,
        )

        with patch(
            "app.email_service.enviar_alerta_jornada", new_callable=AsyncMock
        ) as alerta_cambio:
            alerta_cambio.return_value = 0
            nueva_fecha_hora = datetime.now() + timedelta(days=5)
            update_response = self.client.patch(
                f"/api/jornadas/{jornada_id}",
                headers=headers,
                json={
                    "estado": "pospuesta",
                    "fecha_hora": nueva_fecha_hora.isoformat(),
                    "instrucciones": "Nueva fecha confirmada",
                },
            )
        self.assertEqual(update_response.status_code, 200)
        self.assertEqual(update_response.json()["estado"], "pospuesta")
        self.assertEqual(update_response.json()["destinatarios_notificacion"], 1)
        self.assertEqual(update_response.json()["errores_notificacion"], 0)
        self.assertEqual(
            datetime.fromisoformat(update_response.json()["fecha_hora"]),
            nueva_fecha_hora,
        )
        alerta_cambio.assert_awaited_once()
        self.assertEqual(
            alerta_cambio.await_args.kwargs["destinatarios"],
            ["luis.actualizado@doctoryaso.org"],
        )
        self.assertTrue(alerta_cambio.await_args.kwargs["cambio"])

        monthly_visits_response = self.client.get(
            f"/api/voluntarios/{voluntario_id}/jornadas?mes=10&anio=2026",
            headers=volunteer_headers,
        )
        self.assertEqual(monthly_visits_response.status_code, 403)
        coordinator_visits_response = self.client.get(
            f"/api/voluntarios/{voluntario_id}/jornadas?mes=10&anio=2026",
            headers=headers,
        )
        self.assertEqual(coordinator_visits_response.status_code, 200)

        invalid_filter_response = self.client.get(
            f"/api/voluntarios/{voluntario_id}/jornadas?mes=10",
            headers=volunteer_headers,
        )
        self.assertEqual(invalid_filter_response.status_code, 403)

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

        with patch("app.email_service.enviar_correo_verificacion") as email_verification:
            volunteer_registration = self.client.post(
                "/api/auth/register",
                json={
                    "email": "regular-volunteer@example.com",
                    "password": "Secret123",
                    "role": "voluntario",
                },
            )
        self.assertEqual(volunteer_registration.status_code, 201)
        verification_url = email_verification.call_args.kwargs["url_confirmacion"]
        verification_token = parse_qs(urlparse(verification_url).query)["token"][0]
        self.assertEqual(
            self.confirmar_correo_con_sesion(
                "regular-volunteer@example.com",
                "Secret123",
                verification_token,
            ).status_code,
            200,
        )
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

        with patch("app.email_service.enviar_correo_verificacion") as cv_email:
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
        self.assertEqual(
            linked_volunteer_response.json()["estatus_operativo"], "Pendiente"
        )
        cv_id = linked_volunteer_response.json()["id"]

        jornada_data = {
            "fecha_hora": "2026-10-10T09:00:00",
            "lugar_id": institution_id,
            "Pasillero_id": cv_id,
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
        self.assertEqual(
            self.client.post(
                "/api/jornadas/", headers=cg_headers, json=jornada_data
            ).status_code,
            400,
        )
        cv_verification_url = cv_email.call_args.kwargs["url_confirmacion"]
        self.assertEqual(
            self.establecer_contrasena_con_enlace(
                cv_verification_url,
                "LinkedCv123!",
            ).status_code,
            200,
        )
        jornada_response = self.client.post(
            "/api/jornadas/", headers=cg_headers, json=jornada_data
        )
        self.assertEqual(jornada_response.status_code, 201)
        self.assertEqual(jornada_response.json()["estado"], "programada")
        self.assertEqual(
            jornada_response.json()["Pasillero_id"], cv_id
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
                "email": "Admin@Example.com",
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
        self.assertEqual(deactivate_response.status_code, 405)

        delete_response = self.client.delete(
            f"/api/coordinadores/{second_id}",
            headers=headers,
        )
        self.assertEqual(delete_response.status_code, 200)

        last_active_response = self.client.patch(
            "/api/coordinadores/1",
            headers=headers,
            json={"activo": False},
        )
        self.assertEqual(last_active_response.status_code, 405)

        change_response = self.client.post(
            "/api/auth/change-password",
            headers=headers,
            json={
                "old_password": "Secret123",
                "new_password": "NewSecret123!",
            },
        )
        self.assertEqual(change_response.status_code, 200)

        with (
            patch.dict("os.environ", {"APP_URL": "https://yaso.example.org"}),
            patch.object(auth_router, "FastMail") as fast_mail,
        ):
            fast_mail.return_value.send_message = AsyncMock()
            forgot_response = self.client.post(
                "/api/auth/forgot-password",
                json={"email": "ADMIN@example.com"},
            )
        self.assertEqual(forgot_response.status_code, 200)
        self.assertEqual(
            forgot_response.json()["message"],
            "Si el correo existe en nuestro sistema, recibirás un enlace de recuperación.",
        )
        self.assertNotIn("reset_token", forgot_response.json())
        sent_message = fast_mail.return_value.send_message.await_args.args[0]
        self.assertEqual(sent_message.subtype, MessageType.html)
        self.assertEqual(sent_message.recipients[0].email, "Admin@example.com")
        anchor_parser = AnchorParser()
        anchor_parser.feed(sent_message.body)
        reset_url = urlparse(anchor_parser.hrefs[0])
        self.assertEqual(reset_url.scheme, "https")
        self.assertEqual(reset_url.netloc, "yaso.example.org")
        self.assertEqual(reset_url.path, "/reset-password.html")
        self.assertNotIn("localhost", anchor_parser.hrefs[0])
        self.assertNotIn("127.0.0.1", anchor_parser.hrefs[0])
        reset_token = parse_qs(reset_url.query)["token"][0]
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

    def test_coordinator_contacts_are_visible_to_volunteers_but_management_is_restricted(self):
        coordinator = self.client.post(
            "/api/auth/register",
            json={
                "email": "visible-cg@example.com",
                "password": "Secret123",
                "role": "coordinador_general",
            },
        )
        self.assertEqual(coordinator.status_code, 201)
        cg_login = self.client.post(
            "/api/auth/login",
            data={"username": "visible-cg@example.com", "password": "Secret123"},
        )
        cg_headers = {"Authorization": f"Bearer {cg_login.json()['access_token']}"}
        created = self.client.post(
            "/api/coordinadores/",
            headers=cg_headers,
            json={
                "email": "another-cg@example.com",
                "password": "Secret123",
                "nombre": "Otra",
                "apellido": "Coordinadora",
            },
        )
        self.assertEqual(created.status_code, 201)
        second_id = created.json()["id"]

        with patch("app.email_service.enviar_correo_verificacion") as email_verification:
            volunteer = self.client.post(
                "/api/auth/register",
                json={
                    "email": "regular-volunteer@example.com",
                    "password": "Secret123",
                    "role": "voluntario",
                },
            )
        self.assertEqual(volunteer.status_code, 201)
        verification_url = email_verification.call_args.kwargs["url_confirmacion"]
        verification_token = parse_qs(urlparse(verification_url).query)["token"][0]
        self.assertEqual(
            self.confirmar_correo_con_sesion(
                "regular-volunteer@example.com",
                "Secret123",
                verification_token,
            ).status_code,
            200,
        )
        volunteer_login = self.client.post(
            "/api/auth/login",
            data={"username": "regular-volunteer@example.com", "password": "Secret123"},
        )
        volunteer_headers = {
            "Authorization": f"Bearer {volunteer_login.json()['access_token']}"
        }

        contacts = self.client.get("/api/coordinadores/", headers=volunteer_headers)
        self.assertEqual(contacts.status_code, 200)
        self.assertEqual(
            {entry["email"] for entry in contacts.json()},
            {"visible-cg@example.com", "another-cg@example.com"},
        )
        self.assertTrue(all(entry["activo"] for entry in contacts.json()))

        deactivate = self.client.patch(
            f"/api/coordinadores/{second_id}",
            headers=cg_headers,
            json={"activo": False},
        )
        self.assertEqual(deactivate.status_code, 405)
        active_contacts = self.client.get(
            "/api/coordinadores/",
            headers=volunteer_headers,
        )
        self.assertEqual(
            [entry["email"] for entry in active_contacts.json()],
            ["visible-cg@example.com", "another-cg@example.com"],
        )

        forbidden_create = self.client.post(
            "/api/coordinadores/",
            headers=volunteer_headers,
            json={
                "email": "forbidden-cg@example.com",
                "password": "Secret123",
            },
        )
        self.assertEqual(forbidden_create.status_code, 403)
        forbidden_revoke = self.client.delete(
            f"/api/coordinadores/{second_id}",
            headers=volunteer_headers,
        )
        self.assertEqual(forbidden_revoke.status_code, 403)
        self.assertEqual(self.client.get("/api/coordinadores/").status_code, 401)

        self_revoke = self.client.delete(
            "/api/coordinadores/1",
            headers=cg_headers,
        )
        self.assertEqual(self_revoke.status_code, 400)

        deleted = self.client.delete(
            f"/api/coordinadores/{second_id}",
            headers=cg_headers,
        )
        self.assertEqual(deleted.status_code, 200)
        active_contacts = self.client.get(
            "/api/coordinadores/",
            headers=volunteer_headers,
        )
        self.assertEqual(
            [entry["email"] for entry in active_contacts.json()],
            ["visible-cg@example.com"],
        )

        db = database.SessionLocal()
        try:
            inactive_coordinator = models.User(
                email="inactive-cg@example.com",
                hashed_password="hashed",
                role=models.UserRole.COORDINADOR_GENERAL,
                is_active=False,
            )
            db.add(inactive_coordinator)
            db.commit()
            inactive_id = inactive_coordinator.id
        finally:
            db.close()

        delete_inactive = self.client.delete(
            f"/api/coordinadores/{inactive_id}",
            headers=cg_headers,
        )
        self.assertEqual(delete_inactive.status_code, 200)
        recreate_inactive_email = self.client.post(
            "/api/coordinadores/",
            headers=cg_headers,
            json={
                "email": "inactive-cg@example.com",
                "password": "Secret123",
                "nombre": "CG",
                "apellido": "Nuevo",
            },
        )
        self.assertEqual(recreate_inactive_email.status_code, 201)


if __name__ == "__main__":
    unittest.main()