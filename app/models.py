from sqlalchemy import Boolean, Column, Integer, String
from app.database import Base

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