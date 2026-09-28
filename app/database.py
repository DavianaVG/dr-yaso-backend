from sqlalchemy import create_engine, inspect, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

SQLALCHEMY_DATABASE_URL = "sqlite:///./app.db" # O tu URL de PostgreSQL/MySQL

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def ensure_schema() -> None:
    inspector = inspect(engine)
    if "voluntarios" not in inspector.get_table_names():
        return

    volunteer_columns = {column["name"] for column in inspector.get_columns("voluntarios")}
    if "user_id" not in volunteer_columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE voluntarios "
                    "ADD COLUMN user_id INTEGER REFERENCES users(id)"
                )
            )

# Función para obtener la sesión de la BD en las rutas
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()