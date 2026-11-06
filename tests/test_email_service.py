import asyncio
import os
import smtplib
import unittest
from unittest.mock import patch

from app.email_service import (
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
                    nombre_pasillero="Yaso",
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
                        nombre_pasillero="Yaso",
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
                        nombre_pasillero="Yaso",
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
        self.assertIn(
            "Si el botón no funciona, copia y pega este enlace en tu navegador:",
            html,
        )
        self.assertIn(
            "https://yaso.example.org/index.html?action=set-password&amp;token=abc</span>",
            html,
        )
        self.assertLess(
            html.index("</a>"),
            html.index('<span style="color:#6c757d;">'),
        )
        self.assertIn(
            "Si el botón no funciona, copia y pega este enlace en tu navegador:\n"
            "https://yaso.example.org/index.html?action=set-password&token=abc",
            text,
        )
        self.assertIn(
            '<a href="https://yaso.example.org/index.html?action=set-password&amp;token=abc" '
            'style="display:inline-block;',
            html,
        )
        self.assertNotIn("<script", html.lower())

    def test_verification_email_rejects_non_absolute_confirmation_urls(self):
        with patch("app.email_service._enviar_correo") as send_email:
            with self.assertRaisesRegex(ValueError, "URL HTTP o HTTPS absoluta"):
                enviar_correo_verificacion(
                    destinatario="voluntario@example.com",
                    nombre="Ana",
                    url_confirmacion="/index.html?action=login&token=abc",
                )

        send_email.assert_not_called()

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
            "MAIL_USERNAME": "davinagonza2026@gmail.com",
            "MAIL_FROM": "davinagonza2026@gmail.com",
            "MAIL_PASSWORD": "test-smtp-password",
        },
    )
    @patch("app.email_service.smtplib.SMTP")
    def test_configured_gmail_sender_and_smtp_account_match(self, smtp_factory):
        smtp = smtp_factory.return_value.__enter__.return_value

        _enviar_correo(
            "volunteer@example.com",
            "Test",
            "Plain text",
            "<p>HTML</p>",
        )

        message = smtp.send_message.call_args.args[0]
        self.assertEqual(message["From"], "davinagonza2026@gmail.com")
        smtp.login.assert_called_once_with(
            "davinagonza2026@gmail.com", "test-smtp-password"
        )

    @patch.dict(
        os.environ,
        {
            "MAIL_SERVER": "smtp.example.com",
            "MAIL_USERNAME": "personal@gmail.com",
            "MAIL_FROM": "different@gmail.com",
            "MAIL_PASSWORD": "test-smtp-password",
        },
    )
    @patch("app.email_service.smtplib.SMTP")
    def test_sender_different_from_smtp_account_is_rejected(self, smtp_factory):
        with self.assertRaisesRegex(RuntimeError, "MAIL_FROM"):
            _enviar_correo(
                "volunteer@example.com",
                "Test",
                "Plain text",
                "<p>HTML</p>",
            )
        smtp_factory.assert_not_called()

    @patch.dict(
        os.environ,
        {
            "MAIL_SERVER": "smtp.example.com",
            "MAIL_USERNAME": "smtp@gmail.com",
            "MAIL_FROM": "different@gmail.com",
            "MAIL_PASSWORD": "test-smtp-password",
        },
    )
    @patch("app.email_service.smtplib.SMTP")
    def test_nonmatching_sender_and_smtp_account_are_rejected(self, smtp_factory):
        with self.assertRaisesRegex(RuntimeError, "MAIL_FROM"):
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
            errores = asyncio.run(
                enviar_alerta_jornada(
                    destinatarios=["voluntario@example.com"],
                    fecha="28/10/2026",
                    hora="16:00",
                    institucion="Hospital General",
                    nombre_pasillero="Chispita",
                    instrucciones=None,
                )
            )

        self.assertEqual(errores, 1)
        self.assertTrue(any("No se pudieron enviar 1 de 1" in log for log in captured.output))

    def test_cancellation_alert_identifies_cancelled_visit(self):
        with patch("app.email_service._enviar_correo") as send_email:
            asyncio.run(
                enviar_alerta_jornada(
                    destinatarios=["voluntario@example.com"],
                    fecha="28/10/2026",
                    hora="16:00",
                    institucion="Hospital General",
                    nombre_pasillero="Chispita",
                    instrucciones=None,
                    cambio=True,
                    cancelada=True,
                )
            )

        subject, text, html = send_email.call_args.args[1:]
        self.assertIn("Jornada cancelada", subject)
        self.assertIn("ha sido cancelada", text)
        self.assertIn("ha sido cancelada", html)
