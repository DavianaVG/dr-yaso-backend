import logging
import os

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

load_dotenv()

SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./app.db")
connect_args = (
    {"check_same_thread": False}
    if SQLALCHEMY_DATABASE_URL.startswith("sqlite")
    else {}
)
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()
logger = logging.getLogger(__name__)


def ensure_schema() -> None:
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    if "users" in table_names:
        user_columns = {
            column["name"] for column in inspector.get_columns("users")
        }
        if "email_verification_token_id" not in user_columns:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "ALTER TABLE users "
                        "ADD COLUMN email_verification_token_id VARCHAR(128)"
                    )
                )

    if "jornadas" in table_names:
        jornada_columns = {
            column["name"] for column in inspector.get_columns("jornadas")
        }
        jornada_migrations = {
            "Pasillero_coordinador_id": "INTEGER REFERENCES users(id) ON DELETE SET NULL",
            "pasillero_nombre": "VARCHAR(100)",
            "pasillero_apellido": "VARCHAR(100)",
            "pasillero_alias": "VARCHAR(100)",
            "pacientes_ninos": "INTEGER NOT NULL DEFAULT 0",
            "pacientes_adultos": "INTEGER NOT NULL DEFAULT 0",
            "acompanantes": "INTEGER NOT NULL DEFAULT 0",
            "acompanantes_ninos": "INTEGER NOT NULL DEFAULT 0",
            "acompanantes_adultos": "INTEGER NOT NULL DEFAULT 0",
            "personal_medico": "INTEGER NOT NULL DEFAULT 0",
            "personal_enfermeria": "INTEGER NOT NULL DEFAULT 0",
            "personal_apoyo": "INTEGER NOT NULL DEFAULT 0",
            "personal_limpieza": "INTEGER NOT NULL DEFAULT 0",
            "personal_seguridad": "INTEGER NOT NULL DEFAULT 0",
            "pisos_visitados": "INTEGER",
            "emergencia_registrada": "TEXT",
            "observaciones": "TEXT",
            "observaciones_volcada": "TEXT",
        }
        with engine.begin() as connection:
            for column, definition in jornada_migrations.items():
                if column not in jornada_columns:
                    connection.execute(
                        text(f"ALTER TABLE jornadas ADD COLUMN {column} {definition}")
                    )
            if engine.dialect.name == "sqlite" and "pisos_visitados" in jornada_columns:
                valores_heredados_invalidos = connection.execute(
                    text(
                        "SELECT COUNT(*) FROM jornadas "
                        "WHERE pisos_visitados IS NOT NULL "
                        "AND (TRIM(CAST(pisos_visitados AS TEXT)) = '' "
                        "OR TRIM(CAST(pisos_visitados AS TEXT)) GLOB '*[^0-9]*')"
                    )
                ).scalar_one()
                if valores_heredados_invalidos:
                    logger.warning(
                        "Se limpiarán %s valores heredados no numéricos de pisos_visitados.",
                        valores_heredados_invalidos,
                    )
                connection.execute(
                    text(
                        "UPDATE jornadas SET pisos_visitados = CASE "
                        "WHEN TRIM(CAST(pisos_visitados AS TEXT)) != '' "
                        "AND TRIM(CAST(pisos_visitados AS TEXT)) NOT GLOB '*[^0-9]*' "
                        "THEN CAST(TRIM(CAST(pisos_visitados AS TEXT)) AS INTEGER) "
                        "ELSE NULL END "
                        "WHERE pisos_visitados IS NOT NULL"
                    )
                )

    if "voluntarios" in table_names:
        volunteer_columns = {
            column["name"] for column in inspector.get_columns("voluntarios")
        }
        with engine.begin() as connection:
            if "estatus_operativo" not in volunteer_columns:
                connection.execute(
                    text(
                        "ALTER TABLE voluntarios "
                        "ADD COLUMN estatus_operativo VARCHAR(10) "
                        "NOT NULL DEFAULT 'Pendiente'"
                    )
                )
                connection.execute(
                    text(
                        "UPDATE voluntarios "
                        "SET estatus_operativo = CASE "
                        "WHEN activo IS TRUE THEN 'Activo' ELSE 'Inactivo' END"
                    )
                )

            if "user_id" not in volunteer_columns:
                connection.execute(
                    text(
                        "ALTER TABLE voluntarios "
                        "ADD COLUMN user_id INTEGER REFERENCES users(id)"
                    )
                )

            if "jornada_asistencias" in table_names:
                attendance_columns = {
                    column["name"] for column in inspector.get_columns("jornada_asistencias")
                }
                if "voluntario_id" not in attendance_columns:
                    connection.execute(
                        text(
                            "ALTER TABLE jornada_asistencias "
                            "ADD COLUMN voluntario_id INTEGER REFERENCES voluntarios(id)"
                        )
                    )
                if "asistencia_reportada" not in attendance_columns:
                    connection.execute(
                        text(
                            "ALTER TABLE jornada_asistencias "
                            "ADD COLUMN asistencia_reportada BOOLEAN"
                        )
                    )
    if "jornada_asistencias" not in table_names:
        return

    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE jornada_asistencias "
                "SET voluntario_id = ("
                "SELECT id FROM voluntarios "
                "WHERE voluntarios.user_id = jornada_asistencias.user_id"
                ") WHERE voluntario_id IS NULL"
            )
        )

    inspector = inspect(engine)
    attendance_constraints = {
        constraint["name"]
        for constraint in inspector.get_unique_constraints("jornada_asistencias")
    }
    attendance_indexes = {
        index["name"] for index in inspector.get_indexes("jornada_asistencias")
    }
    if (
        "uq_jornada_voluntario" not in attendance_constraints
        and "uq_jornada_voluntario" not in attendance_indexes
    ):
        with engine.begin() as connection:
            connection.execute(
                text(
                    "CREATE UNIQUE INDEX uq_jornada_voluntario "
                    "ON jornada_asistencias (jornada_id, voluntario_id)"
                )
            )

# Función para obtener la sesión de la BD en las rutas
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()