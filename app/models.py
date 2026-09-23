import enum

from sqlalchemy import Boolean, Column, Enum, Integer, String
from app.database import Base


class UserRole(str, enum.Enum):
    COORDINADOR_GENERAL = "coordinador_general"
    COORDINADOR_VISITA = "coordinador_visita"
    VOLUNTARIO = "voluntario"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(Enum(UserRole), default=UserRole.VOLUNTARIO, nullable=False)
    is_active = Column(Boolean, default=True)


class Voluntario(Base):
    __tablename__ = "voluntarios"

    id = Column(Integer, primary_key=True, index=True)
    cedula = Column(String, unique=True, index=True, nullable=False)
    nombre = Column(String, nullable=False)
    apellido = Column(String, nullable=False)
    stage_name = Column(String, nullable=True)  # Campo opcional
    email = Column(String, unique=True, index=True, nullable=False)
    telefono = Column(String, unique=True, nullable=False)
    activo = Column(Boolean, default=True)