from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func
from app.database import Base

class Voluntario(Base):
    __tablename__ = "voluntarios"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String, nullable=False)
    apellido = Column(String, nullable=False)
    cedula = Column(String, unique=True, index=True, nullable=False)
    stage_name = Column(String, nullable=True, index=True)  # Nombre artístico
    email = Column(String, unique=True, index=True, nullable=False) # Correo
    created_at = Column(DateTime(timezone=True), server_default=func.now())