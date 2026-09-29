import enum
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class UserRole(str, enum.Enum):
    COORDINADOR_GENERAL = "coordinador_general"
    VOLUNTARIO = "voluntario"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    nombre = Column(String, nullable=True)
    apellido = Column(String, nullable=True)
    role = Column(Enum(UserRole), default=UserRole.VOLUNTARIO, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    voluntario = relationship("Voluntario", back_populates="user", uselist=False)


class Voluntario(Base):
    __tablename__ = "voluntarios"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=True)
    cedula = Column(String, unique=True, index=True, nullable=False)
    nombre = Column(String, nullable=False)
    apellido = Column(String, nullable=False)
    stage_name = Column(String, nullable=True)  # Campo opcional
    email = Column(String, unique=True, index=True, nullable=False)
    telefono = Column(String, unique=True, nullable=False)
    activo = Column(Boolean, default=True)
    user = relationship("User", back_populates="voluntario")
    attendances = relationship("Attendance", back_populates="voluntario")

    jornadas_coordinadas = relationship("Jornada", back_populates="coordinador_visita")

class Institucion(Base):
    __tablename__ = "instituciones"

    id = Column(Integer, primary_key=True, index=True)
    nombre_lugar = Column(String(200), unique=True, nullable=False)
    direccion = Column(String(300), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    jornadas = relationship("Jornada", back_populates="institucion")


class EstadoJornada(str, enum.Enum):
    PROGRAMADA = "programada"
    POSPUESTA = "pospuesta"
    CANCELADA = "cancelada"
    COMPLETADA = "completada"


class Jornada(Base):
    __tablename__ = "jornadas"

    id = Column(Integer, primary_key=True, index=True)
    fecha_hora = Column(DateTime, nullable=False)
    lugar_id = Column(Integer, ForeignKey("instituciones.id", ondelete="RESTRICT"), nullable=False)
    coordinador_visita_id = Column(Integer, ForeignKey("voluntarios.id"), nullable=False)
    estado = Column(Enum(EstadoJornada), default=EstadoJornada.PROGRAMADA, nullable=False)
    instrucciones_convocatoria = Column(Text, nullable=True)
    comentarios_cg = Column(Text, nullable=True)
    personas_impactadas = Column(Integer, nullable=True)

    institucion = relationship("Institucion", back_populates="jornadas")
    coordinador_visita = relationship("Voluntario", back_populates="jornadas_coordinadas")

class VisitStatus(str, enum.Enum):
    PROGRAMMED = "programada"
    COMPLETED = "completada"
    CANCELLED = "cancelada"


class AttendanceStatus(str, enum.Enum):
    PRESENT = "presente"
    ABSENT = "ausente"
    JUSTIFIED = "justificado"


class Visit(Base):
    __tablename__ = "visits"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(100), nullable=False)
    location = Column(String(200), nullable=False)
    scheduled_at = Column(DateTime, nullable=False)
    description = Column(Text, nullable=True)
    status = Column(Enum(VisitStatus), default=VisitStatus.PROGRAMMED, nullable=False)
    closing_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    attendances = relationship("Attendance", back_populates="visit", cascade="all, delete-orphan")


class Attendance(Base):
    __tablename__ = "attendances"

    id = Column(Integer, primary_key=True, index=True)
    visit_id = Column(Integer, ForeignKey("visits.id"), nullable=False)
    voluntario_id = Column(Integer, ForeignKey("voluntarios.id"), nullable=False)
    status = Column(Enum(AttendanceStatus), default=AttendanceStatus.PRESENT, nullable=False)
    notes = Column(Text, nullable=True)

    visit = relationship("Visit", back_populates="attendances")
    voluntario = relationship("Voluntario", back_populates="attendances")