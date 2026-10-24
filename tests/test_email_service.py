import asyncio
import os
import smtplib
import unittest
from unittest.mock import patch

from app.email_service import (
    OFFICIAL_MAIL_FROM,
    _enviar_correo,
    enviar_alerta_jornada,
    enviar_correo_verificacion,
)


class EmailServiceTests(unittest.TestCase):
    @patch.dict(os.environ, {"APP_URL": "https://yaso.example.org/app/"})
    def test_new_journey_alert_contains_styled_portal_link_and_idempotency_note(self):
        with patch("app.email_service._enviar_correo") as send_email:
            asyncio.run(
                enviar_alerta_jornada(
                    destinatarios=["voluntario@example.com"],
                    fecha="28/10/2026",
                    hora="16:00",
                    institucion="Hospital <Central>",
                    nombre_pasillero="Dra. Yaso",
                    instrucciones="Llevar <material> & agua",
                )
            )

        _, text, html = send_email.call_args.args[1:]
        expected_url = (
            "https://yaso.example.org/app/convocatorias#grid-convocatorias"
        )
        self.assertIn(expected_url, text)
        self.assertIn(f'href="{expected_url}"', html)
        self.assertIn("Confirmar Asistencia en el Sistema", html)
        self.assertIn("idempotente", text)
        self.assertIn("idempotente", html)
        self.assertIn("#dc3545", html)
        self.assertIn("Hospital &lt;Central&gt;", html)
        self.assertIn("Llevar &lt;material&gt; &amp; agua", html)

    def test_new_journey_alert_requires_app_url(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("APP_URL", None)
            with self.assertRaisesRegex(ValueError, "APP_URL"):
                asyncio.run(
                    enviar_alerta_jornada(
                        destinatarios=["voluntario@example.com"],
                        fecha="28/10/2026",
                        hora="16:00",
                        institucion="Hospital General",
                        nombre_pasillero="Dra. Yaso",
                        instrucciones=None,
                    )
                )

    def test_invalid_portal_url_is_reported(self):
        with patch.dict(os.environ, {"APP_URL": "javascript:alert(1)"}):
            with self.assertRaisesRegex(ValueError, "APP_URL"):
                asyncio.run(
                    enviar_alerta_jornada(
                        destinatarios=["voluntario@example.com"],
                        fecha="28/10/2026",
                        hora="16:00",
                        institucion="Hospital General",
                        nombre_pasillero="Dra. Yaso",
                        instrucciones=None,
                    )
                )

    def test_verification_email_has_escaped_name_and_confirmation_link(self):
        with patch("app.email_service._enviar_correo") as send_email:
            enviar_correo_verificacion(
                destinatario="voluntario@example.com",
                nombre="<Ana & Luis>",
                url_confirmacion="https://yaso.example.org/index.html?action=login&token=abc",
            )

        recipient, subject, text, html = send_email.call_args.args
        self.assertEqual(recipient, "voluntario@example.com")
        self.assertIn("Confirma tu correo", subject)
        self.assertIn("<Ana & Luis>", text)
        self.assertIn(
            'href="https://yaso.example.org/index.html?action=login&amp;token=abc"',
            html,
        )
        self.assertIn("&lt;Ana &amp; Luis&gt;", html)
        self.assertIn("24 horas", text)

    def test_manual_volunteer_email_invites_recipient_to_create_password(self):
        with patch("app.email_service._enviar_correo") as send_email:
            enviar_correo_verificacion(
                destinatario="voluntario@example.com",
                nombre="Ana",
                url_confirmacion="https://yaso.example.org/index.html?action=set-password&token=abc",
                establecer_contrasena=True,
            )

        recipient, subject, text, html = send_email.call_args.args
        self.assertEqual(recipient, "voluntario@example.com")
        self.assertIn("crea tu contraseña", subject.lower())
        self.assertIn("crea una contraseña", text)
        self.assertIn("Crear contraseña y activar cuenta", html)
        self.assertIn(
            'href="https://yaso.example.org/index.html?action=set-password&amp;token=abc"',
            html,
        )

    def test_verification_email_reports_smtp_failures(self):
        with (
            patch(
                "app.email_service._enviar_correo",
                side_effect=smtplib.SMTPException("SMTP unavailable"),
            ),
            self.assertLogs("app.email_service", level="ERROR"),
            self.assertRaisesRegex(RuntimeError, "No se pudo enviar"),
        ):
            enviar_correo_verificacion(
                destinatario="voluntario@example.com",
                nombre="Ana",
                url_confirmacion="https://api.example.org/api/auth/confirmar-correo?token=abc",
            )

    @patch.dict(
        os.environ,
        {
            "MAIL_SERVER": "smtp.example.com",
            "MAIL_PORT": "587",
            "MAIL_USERNAME": OFFICIAL_MAIL_FROM,
            "MAIL_PASSWORD": "test-smtp-password",
        },
    )
    @patch("app.email_service.smtplib.SMTP")
    def test_sender_is_official_and_smtp_auth_uses_official_account(self, smtp_factory):
        smtp = smtp_factory.return_value.__enter__.return_value

        _enviar_correo(
            "volunteer@example.com",
            "Test",
            "Plain text",
            "<p>HTML</p>",
        )

        message = smtp.send_message.call_args.args[0]
        self.assertEqual(message["From"], OFFICIAL_MAIL_FROM)
        smtp.login.assert_called_once_with(OFFICIAL_MAIL_FROM, "test-smtp-password")

    @patch.dict(
        os.environ,
        {
            "MAIL_SERVER": "smtp.example.com",
            "MAIL_USERNAME": "personal@gmail.com",
            "MAIL_PASSWORD": "test-smtp-password",
        },
    )
    @patch("app.email_service.smtplib.SMTP")
    def test_personal_smtp_username_is_rejected(self, smtp_factory):
        with self.assertRaisesRegex(RuntimeError, "MAIL_USERNAME"):
            _enviar_correo(
                "volunteer@example.com",
                "Test",
                "Plain text",
                "<p>HTML</p>",
            )
        smtp_factory.assert_not_called()

    def test_smtp_error_does_not_escape_alert_sender(self):
        with (
            patch(
                "app.email_service._enviar_correo",
                side_effect=smtplib.SMTPException("SMTP unavailable"),
            ),
            self.assertLogs("app.email_service", level="WARNING") as captured,
        ):
            asyncio.run(
                enviar_alerta_jornada(
                    destinatarios=["voluntario@example.com"],
                    fecha="28/10/2026",
                    hora="16:00",
                    institucion="Hospital General",
                    nombre_pasillero="Dr. Chispita",
                    instrucciones=None,
                )
            )

        self.assertTrue(any("No se pudieron enviar 1 de 1" in log for log in captured.output))

    def test_cancellation_alert_identifies_cancelled_visit(self):
        with patch("app.email_service._enviar_correo") as send_email:
            asyncio.run(
                enviar_alerta_jornada(
                    destinatarios=["voluntario@example.com"],
                    fecha="28/10/2026",
                    hora="16:00",
                    institucion="Hospital General",
                    nombre_pasillero="Dr. Chispita",
                    instrucciones=None,
                    cambio=True,
                    cancelada=True,
                )
            )

        subject, text, html = send_email.call_args.args[1:]
        self.assertIn("Jornada cancelada", subject)
        self.assertIn("ha sido cancelada", text)
        self.assertIn("ha sido cancelada", html)
