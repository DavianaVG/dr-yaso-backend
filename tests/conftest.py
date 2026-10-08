import sys
from pathlib import Path

# Agregar la raíz del proyecto al path de Python
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # Cumple con Ruff PLR0402
from app.database import Base, get_db
from app.main import app
from app.security import create_access_token, get_password_hash

# Configuración de SQLite en memoria
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db():
    # Registrar explícitamente las clases de modelos para que Base.metadata contenga 'instituciones'
    _ = (models.Institucion, models.Jornada, models.User)

    Base.metadata.create_all(bind=engine)
    db_session = TestingSessionLocal()
    try:
        yield db_session
    finally:
        db_session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def auth_headers_cg(db):
    user = models.User(
        email="cg@test.com",
        hashed_password=get_password_hash("password123"),
        role=models.UserRole.COORDINADOR_GENERAL,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(data={"sub": user.email, "role": user.role.value})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers_voluntario(db):
    user = models.User(
        email="voluntario@test.com",
        hashed_password=get_password_hash("password123"),
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(data={"sub": user.email, "role": user.role.value})
    return {"Authorization": f"Bearer {token}"}