# models.py
from sqlalchemy import Boolean, Column, Integer, String
from app.database import Base

class Voluntario(Base):
    __tablename__ = "voluntarios"

    id = Column(Integer, primary_key=True, index=True) # <- Corregido aquí
    cedula = Column(String, unique=True, index=True)
    nombre = Column(String)
    apellido = Column(String)
    stage_name = Column(String, nullable=True)
    email = Column(String)
    telefono = Column(String)
    activo = Column(Boolean, default=True)