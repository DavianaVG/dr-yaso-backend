# Proyecto YASO 2026 - Backend

Este es el repositorio del backend para el proyecto YASO. Se encarga de gestionar la lógica de negocio, la base de datos y la autenticación de usuarios.

## 🛠️ Tecnologías utilizadas
* Python 3.14 o superior
*  FastAPI 
* PostgreSQL

## 📋 Prerrequisitos
Antes de empezar, asegúrate de tener instalado Python,PostgreSQL y Git en tu sistema.

## 🚀 Instalación y uso

1. Clonar el repositorio:
   ```bash
   git clone [https://github.com/DavianaVG/dr-yaso-backend.git](https://github.com/DavianaVG/dr-yaso-backend.git)

## Enlaces de correo

Inicia el servidor local con `python run.py`; Uvicorn escucha en
`127.0.0.1:8000` con recarga habilitada. También puedes iniciarlo con
`python -m app.main`. El backend sirve el frontend desde la
misma URL. Configura `APP_URL` en `.env` con la URL base pública del portal
(en desarrollo: `http://localhost:8000`). Las alertas de nuevas jornadas
enlazan a `{APP_URL}/convocatorias#grid-convocatorias`. Esa vista requiere
que el voluntario haya iniciado sesión; si no hay una sesión activa, se
redirige al inicio de sesión.

Los enlaces de confirmación de correo y de creación/restablecimiento de
contraseña usan `APP_URL`, la URL base pública del portal. Por ejemplo, el enlace
de confirmación abre `{APP_URL}/index.html?action=login&token=...` y el de
recuperación abre `{APP_URL}/reset-password.html?token=...`.
El enlace de confirmación abre el portal con el token en la query; no activa la
cuenta por sí solo. La persona debe iniciar sesión con las
credenciales de la cuenta destinataria para confirmar; los tokens vencen en 24
horas y no se pueden reutilizar.

Cuando un Coordinador General registra manualmente a un voluntario, el sistema
envía un enlace de un solo uso a
`{APP_URL}/index.html?action=set-password&token=...`. El voluntario establece
su primera contraseña en el portal y, al guardarla, la cuenta queda activada.
Ese enlace es la autorización para definir la contraseña, por lo que debe
tratarse como una credencial privada; vence en 24 horas y no se puede reutilizar.

El envío SMTP requiere `MAIL_SERVER`, `MAIL_USERNAME` y `MAIL_PASSWORD`.
`MAIL_FROM` configura el remitente y debe coincidir con `MAIL_USERNAME`. En
producción, configura ambos con el buzón institucional automático, por ejemplo
`no-reply@doctoryaso.org`, para que los coordinadores no dependan de una bandeja
personal.
Configura `APP_URL` también en producción para que los enlaces de correo apunten
al dominio público y no a una dirección local.
El listado administrativo muestra voluntarios pendientes con su estado, mientras
que las alertas de jornadas se envían únicamente a los voluntarios activos con
correo válido.

## Limpieza de correos ficticios

Para revisar cuántos usuarios y perfiles voluntarios usan el dominio reservado
`@example.com`, ejecuta `python scripts/cleanup_example_users.py`. La limpieza
es de simulación por defecto. Para eliminar esos usuarios y perfiles junto con
sus datos asociados, conservando las jornadas y quitando únicamente la
asignación del pasillero eliminado, ejecuta
`python scripts/cleanup_example_users.py --apply`.

En la vista de convocatorias, los coordinadores pueden eliminar cualquier
jornada. La eliminación es permanente e incluye sus asistencias y datos del
informe.