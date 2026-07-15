from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# URL de conexión a tu PostgreSQL local
# NOTA: Ls contraseña de Postgres es "postgres".
# Asegúrate de tener creada una base de datos llamada "dr_yaso" en tu Postgres.
DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/dr_yaso"

# Crea el motor de la base de datos
engine = create_engine(DATABASE_URL)

# Crea la sesión para interactuar con la base de datos
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Clase base de la que heredarán tus modelos
Base = declarative_base()

# Función para obtener la base de datos en tus rutas (muy útil más adelante)
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close() 