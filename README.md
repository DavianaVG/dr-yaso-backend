# Proyecto YASO 2026 - Backend

Este es el repositorio del backend para el proyecto YASO. Se encarga de gestionar la lógica de negocio, la base de datos y la autenticación de usuarios.

## 🛠️ Tecnologías utilizadas
* Python 3.14 o superior
*  FastAPI 
* PostgreSQL

## 📋 Prerrequisitos
Antes de empezar, asegúrate de tener Python, Git y Docker Desktop (o Docker
Engine con Docker Compose) instalados.

## 🚀 Instalación y uso

1. Clonar el repositorio:
   ```bash
   git clone [https://github.com/DavianaVG/dr-yaso-backend.git](https://github.com/DavianaVG/dr-yaso-backend.git)
   ```

## PostgreSQL con Docker

Docker Compose inicia PostgreSQL sin contenerizar FastAPI. Desde la raíz del
proyecto, ejecuta:

```bash
docker compose up -d
```

La base queda disponible en `localhost:5432` y conserva sus datos en el volumen
`postgres_data`. Para conectarte desde una extensión de PostgreSQL en VS Code,
usa estos parámetros:

| Campo | Valor predeterminado |
| --- | --- |
| Host | `localhost` |
| Puerto | `5432` |
| Base de datos | `yaso_db` |
| Usuario | `yaso` |
| Contraseña | `yaso_local_dev` |

Estos valores son solo para desarrollo local. Puedes cambiarlos con las
variables `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` y `POSTGRES_PORT`
en tu archivo `.env` (que no se versiona).

Para que FastAPI use este PostgreSQL, configura también `DATABASE_URL` en `.env`:

```dotenv
DATABASE_URL=postgresql+psycopg://yaso:yaso_local_dev@localhost:5432/yaso_db
```

Después instala las dependencias con `pip install -r requirements.txt` y ejecuta
la aplicación como de costumbre con `python run.py`. Si `DATABASE_URL` no está
configurada, la aplicación conserva su configuración SQLite local.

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
`MAIL_USERNAME` debe ser la cuenta autorizada para SMTP y `MAIL_FROM` debe
coincidir con ella. Para Gmail, usa una contraseña de aplicación de esa misma
cuenta; no uses la contraseña normal de inicio de sesión.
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

## Histórico y sesiones

El acceso JWT dura 12 horas. Mientras exista actividad, el frontend solicita
un token nuevo al endpoint autenticado `/api/auth/refresh` al acercarse la
expiración; una sesión inactiva no se renueva.

El botón «Nueva Jornada Manual» registra una visita histórica como completada
y no envía alertas. Requiere institución, fecha y hora, y un Pasillero activo:
un voluntario o un Coordinador General con nombre y apellido registrados. Los
nombres de asistentes se capturan uno por línea. El detalle conserva las
métricas de pacientes, acompañantes y personal, pisos, emergencia y las
observaciones de la visita y de la volcada. El mismo detalle puede exportarse
por jornada a Excel o PDF.

El endpoint `/api/jornadas/pasilleros-disponibles` lista voluntarios activos y
Coordinadores Generales con nombre completo para los selectores
administrativos. La asignación en vivo usa
`PATCH /api/jornadas/{id}/pasillero`; las nuevas columnas y la tabla de
asistentes históricos se agregan automáticamente mediante `ensure_schema()`.