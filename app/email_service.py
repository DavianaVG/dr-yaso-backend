import asyncio
import logging
import os
import smtplib
from email.message import EmailMessage
from html import escape
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
DEFAULT_MAIL_FROM = "losteques@doctoryaso.com"


class EmailDeliveryError(RuntimeError):
    pass


def obtener_app_url() -> str:
    app_url = os.getenv("APP_URL")
    if not app_url:
        raise ValueError("APP_URL debe configurarse con la URL pública de la aplicación.")

    app_url = app_url.rstrip("/")
    parsed_url = urlsplit(app_url)
    if (
        parsed_url.scheme not in {"http", "https"}
        or not parsed_url.netloc
        or parsed_url.query
        or parsed_url.fragment
    ):
        raise ValueError("APP_URL debe ser una URL HTTP o HTTPS válida sin query ni fragmento.")
    return app_url


def _obtener_url_convocatorias() -> str:
    return f"{obtener_app_url()}/convocatorias#grid-convocatorias"


def enviar_correo_verificacion(
    destinatario: str,
    nombre: str,
    url_confirmacion: str,
    establecer_contrasena: bool = False,
) -> None:
    parsed_url = urlsplit(url_confirmacion)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        raise ValueError("url_confirmacion debe ser una URL HTTP o HTTPS absoluta.")

    asunto = (
        "Activa tu cuenta y crea tu contraseña - Doctor Yaso"
        if establecer_contrasena
        else "Confirma tu correo electrónico - Doctor Yaso"
    )
    enlace = escape(url_confirmacion, quote=True)
    nombre_seguro = escape(nombre)
    accion = (
        "crea una contraseña para activar tu cuenta de voluntario"
        if establecer_contrasena
        else "confirma tu correo electrónico para activar tu cuenta de voluntario"
    )
    texto = (
        f"Hola {nombre}, {accion}.\n"
        "Este enlace es válido durante 24 horas.\n\n"
        "Si el botón no funciona, copia y pega este enlace en tu navegador:\n"
        f"{url_confirmacion}"
    )
    titulo = (
        "Crea tu contraseña y activa tu cuenta"
        if establecer_contrasena
        else "Confirma tu correo"
    )
    descripcion = (
        "Elige una contraseña segura para activar tu cuenta de voluntario."
        if establecer_contrasena
        else "Confirma tu dirección de correo para activar tu cuenta de voluntario."
    )
    texto_boton = (
        "Crear contraseña y activar cuenta"
        if establecer_contrasena
        else "Confirmar correo electrónico"
    )
    html = f"""<!doctype html>
    <html lang="es">
      <body style="margin:0;padding:24px 12px;background-color:#f1f3f5;font-family:Arial,Helvetica,sans-serif;color:#343a40;">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;margin:0 auto;background:#ffffff;border:1px solid #dee2e6;border-radius:8px;">
          <tr><td style="padding:24px 28px;background:#dc3545;color:#ffffff;">
            <h1 style="margin:0;font-size:22px;">Doctor Yaso</h1>
          </td></tr>
          <tr><td style="padding:28px;">
            <h2 style="margin:0 0 12px;font-size:20px;">{titulo}</h2>
            <p style="font-size:15px;line-height:1.6;">Hola {nombre_seguro}, {descripcion}</p>
            <p style="text-align:center;padding:12px 0 20px;">
              <a href="{enlace}" style="display:inline-block;padding:14px 24px;border-radius:6px;background:#dc3545;color:#ffffff;text-decoration:none;font-weight:700;">{texto_boton}</a>
            </p>
            <p style="font-size:13px;line-height:1.5;word-break:break-all;">Si el botón no funciona, copia y pega este enlace en tu navegador:<br><span style="color:#6c757d;">{enlace}</span></p>
            <p style="font-size:13px;line-height:1.5;color:#6c757d;">El enlace vence en 24 horas. Si no solicitaste esta cuenta, puedes ignorar este mensaje.</p>
          </td></tr>
        </table>
      </body>
    </html>"""
    try:
        _enviar_correo(destinatario, asunto, texto, html)
    except (OSError, smtplib.SMTPException, RuntimeError, ValueError) as error:
        logger.exception("No se pudo enviar el correo de verificación a %s.", destinatario)
        raise EmailDeliveryError(
            "No se pudo enviar el correo de verificación."
        ) from error


def _enviar_correo(destinatario: str, asunto: str, texto: str, html: str) -> None:
    servidor = os.getenv("MAIL_SERVER")
    usuario = os.getenv("MAIL_USERNAME")
    remitente = os.getenv("MAIL_FROM") or usuario
    contrasena = os.getenv("MAIL_PASSWORD")
    puerto = int(os.getenv("MAIL_PORT", "587"))
    if not servidor:
        raise RuntimeError("MAIL_SERVER debe estar configurado.")
    if not usuario:
        raise RuntimeError("MAIL_USERNAME debe estar configurado.")
    if remitente != usuario:
        raise RuntimeError("MAIL_FROM debe coincidir con MAIL_USERNAME.")
    if not contrasena:
        raise RuntimeError("MAIL_PASSWORD debe contener la contraseña de aplicación de Gmail.")

    mensaje = EmailMessage()
    mensaje["Subject"] = asunto
    mensaje["From"] = remitente
    mensaje["To"] = destinatario
    mensaje.set_content(texto)
    mensaje.add_alternative(html, subtype="html")

    with smtplib.SMTP(servidor, puerto, timeout=20) as smtp:
        smtp.starttls()
        smtp.login(usuario, contrasena)
        smtp.send_message(mensaje)


async def enviar_alerta_jornada(
    destinatarios: list[str],
    fecha: str,
    hora: str,
    institucion: str,
    nombre_pasillero: str,
    instrucciones: str | None,
    *,
    cambio: bool = False,
    cancelada: bool = False,
) -> int:
    if not destinatarios:
        return 0

    asunto = (
        "Jornada cancelada - Doctor Yaso"
        if cancelada
        else "Actualización de jornada - Doctor Yaso"
        if cambio
        else "Nueva jornada programada - Doctor Yaso"
    )
    encabezado = (
        "La jornada ha sido cancelada"
        if cancelada
        else "La jornada ha sido actualizada"
        if cambio
        else "Se ha programado una nueva jornada"
    )
    texto = (
        f"{encabezado}.\n"
        f"Fecha: {fecha}\n"
        f"Hora: {hora}\n"
        f"Institución: {institucion}\n"
        f"Pasillero: {nombre_pasillero}\n"
        f"Instrucciones: {instrucciones or 'Sin instrucciones especiales.'}"
    )
    cuerpo_instrucciones = instrucciones or "Sin instrucciones especiales."
    mostrar_cta = not cambio and not cancelada
    if mostrar_cta:
        url_convocatorias = _obtener_url_convocatorias()
        texto += (
            f"\nVer convocatoria y confirmar asistencia: {url_convocatorias}\n"
            "La confirmación se registra de forma idempotente en la plataforma."
        )
        bloque_cta = f"""
            <tr>
                <td align="center" style="padding:24px 24px 8px;">
                    <a href="{escape(url_convocatorias, quote=True)}"
                       style="display:inline-block;background-color:#dc3545;color:#ffffff;text-decoration:none;font-weight:700;padding:14px 24px;border-radius:6px;">
                        Confirmar Asistencia en el Sistema
                    </a>
                </td>
            </tr>
            <tr>
                <td style="padding:8px 24px 24px;color:#6c757d;font-size:13px;line-height:1.5;text-align:center;">
                    La confirmación se registra de forma idempotente a través de la plataforma.
                    Si ya confirmaste, no se creará una respuesta duplicada.
                </td>
            </tr>
        """
    else:
        bloque_cta = ""

    html = f"""<!doctype html>
    <html lang="es">
      <body style="margin:0;padding:0;background-color:#f1f3f5;font-family:Arial,Helvetica,sans-serif;color:#343a40;">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#f1f3f5;padding:24px 12px;">
          <tr>
            <td align="center">
              <table role="presentation" width="600" cellspacing="0" cellpadding="0" style="width:100%;max-width:600px;background-color:#ffffff;border:1px solid #dee2e6;border-radius:8px;overflow:hidden;">
                <tr>
                  <td style="background-color:#dc3545;color:#ffffff;padding:24px 28px;">
                    <h1 style="margin:0;font-size:22px;line-height:1.3;">Doctor Yaso</h1>
                    <p style="margin:6px 0 0;font-size:14px;">Convocatoria de jornada</p>
                  </td>
                </tr>
                <tr>
                  <td style="padding:28px 28px 12px;">
                    <h2 style="margin:0 0 10px;color:#343a40;font-size:20px;line-height:1.4;">{escape(asunto)}</h2>
                    <p style="margin:0;color:#495057;font-size:15px;line-height:1.6;">{escape(encabezado)}.</p>
                  </td>
                </tr>
                <tr>
                  <td style="padding:12px 28px;">
                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse:collapse;font-size:14px;">
                      <tr>
                        <td style="padding:10px 12px;border-bottom:1px solid #dee2e6;color:#6c757d;font-weight:700;width:145px;">Fecha</td>
                        <td style="padding:10px 12px;border-bottom:1px solid #dee2e6;color:#343a40;">{escape(fecha)}</td>
                      </tr>
                      <tr>
                        <td style="padding:10px 12px;border-bottom:1px solid #dee2e6;color:#6c757d;font-weight:700;">Hora</td>
                        <td style="padding:10px 12px;border-bottom:1px solid #dee2e6;color:#343a40;">{escape(hora)}</td>
                      </tr>
                      <tr>
                        <td style="padding:10px 12px;border-bottom:1px solid #dee2e6;color:#6c757d;font-weight:700;">Institución</td>
                        <td style="padding:10px 12px;border-bottom:1px solid #dee2e6;color:#343a40;">{escape(institucion)}</td>
                      </tr>
                      <tr>
                        <td style="padding:10px 12px;color:#6c757d;font-weight:700;">Pasillero</td>
                        <td style="padding:10px 12px;color:#343a40;">{escape(nombre_pasillero)}</td>
                      </tr>
                    </table>
                  </td>
                </tr>
                <tr>
                  <td style="padding:8px 28px 16px;">
                    <p style="margin:0 0 6px;color:#6c757d;font-size:14px;font-weight:700;">Instrucciones</p>
                    <p style="margin:0;background-color:#f8f9fa;border-left:4px solid #dc3545;padding:12px;color:#495057;font-size:14px;line-height:1.6;white-space:pre-line;">{escape(cuerpo_instrucciones)}</p>
                  </td>
                </tr>
                {bloque_cta}
                <tr>
                  <td style="background-color:#f8f9fa;border-top:1px solid #dee2e6;padding:16px 28px;color:#6c757d;font-size:12px;line-height:1.5;">
                    Este es un mensaje automático de Doctor Yaso. Consulta la plataforma para revisar los detalles de la jornada.
                  </td>
                </tr>
              </table>
            </td>
          </tr>
        </table>
      </body>
    </html>"""

    errores = 0
    for destinatario in dict.fromkeys(destinatarios):
        try:
            await asyncio.to_thread(
                _enviar_correo, destinatario, asunto, texto, html
            )
        except (OSError, smtplib.SMTPException, RuntimeError, ValueError):
            logger.exception("No se pudo enviar una alerta de jornada por correo.")
            errores += 1

    if errores:
        logger.warning(
            "No se pudieron enviar %s de %s alertas de jornada.",
            errores,
            len(set(destinatarios)),
        )
    return errores
