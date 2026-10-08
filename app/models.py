import enum
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


# ==========================================
# ENUMS
# ==========================================
class UserRole(str, enum.Enum):
    COORDINADOR_GENERAL = "coordinador_general"
    VOLUNTARIO = "voluntario"


class EstadoJornada(str, enum.Enum):
    PROGRAMADA = "programada"
    POSPUESTA = "pospuesta"
    CANCELADA = "cancelada"
    COMPLETADA = "completada"


class RolEnVisita(str, enum.Enum):
    CV = "CV"  # Coordinador de Visita en esta jornada
    VOLUNTARIO_ACOMPANANTE = "VOLUNTARIO_ACOMPANANTE"


# ==========================================
# MODELOS
# ==========================================
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    nombre = Column(String, nullable=True)
    apellido = Column(String, nullable=True)
    role = Column(Enum(UserRole), default=UserRole.VOLUNTARIO, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relaciones
    voluntario = relationship("Voluntario", back_populates="user", uselist=False)
    asistencias = relationship("JornadaAsistencia", back_populates="user", cascade="all, delete-orphan")


class Voluntario(Base):
    __tablename__ = "voluntarios"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=True)
    cedula = Column(String, unique=True, index=True, nullable=False)
    nombre = Column(String, nullable=False)
    apellido = Column(String, nullable=False)
    stage_name = Column(String, nullable=True)  # Nombre de payaso / artístico
    email = Column(String, unique=True, index=True, nullable=False)
    telefono = Column(String, unique=True, nullable=False)
    activo = Column(Boolean, default=True)

    # Relaciones
    user = relationship("User", back_populates="voluntario")
    jornadas_coordinadas = relationship("Jornada", back_populates="coordinador_visita")


class Institucion(Base):
    __tablename__ = "instituciones"

    id = Column(Integer, primary_key=True, index=True)
    nombre_lugar = Column(String(200), unique=True, nullable=False)
    direccion = Column(String(300), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    # Relaciones
    jornadas = relationship("Jornada", back_populates="institucion")


class Jornada(Base):
    __tablename__ = "jornadas"

    id = Column(Integer, primary_key=True, index=True)
    fecha_hora = Column(DateTime, nullable=False)
    lugar_id = Column(Integer, ForeignKey("instituciones.id", ondelete="RESTRICT"), nullable=False)
    coordinador_visita_id = Column(Integer, ForeignKey("voluntarios.id"), nullable=True)
    estado = Column(Enum(EstadoJornada), default=EstadoJornada.PROGRAMADA, nullable=False)
    instrucciones_convocatoria = Column(Text, nullable=True)
    comentarios_cg = Column(Text, nullable=True)

    # Métricas de Cierre e Impacto
    beneficiarios_directos = Column(Integer, default=0)
    beneficiarios_indirectos = Column(Integer, default=0)
    observaciones_cierre = Column(Text, nullable=True)
    cerrada_el = Column(DateTime, nullable=True)

    # Relaciones
    institucion = relationship("Institucion", back_populates="jornadas")
    coordinador_visita = relationship("Voluntario", back_populates="jornadas_coordinadas")
    asistencias = relationship("JornadaAsistencia", back_populates="jornada", cascade="all, delete-orphan")


class JornadaAsistencia(Base):
    __tablename__ = "jornada_asistencias"

    id = Column(Integer, primary_key=True, index=True)
    jornada_id = Column(Integer, ForeignKey("jornadas.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    asistio = Column(Boolean, default=True)
    rol_en_visita = Column(Enum(RolEnVisita), default=RolEnVisita.VOLUNTARIO_ACOMPANANTE, nullable=False)
    registrado_el = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relaciones
    jornada = relationship("Jornada", back_populates="asistencias")
    user = relationship("User", back_populates="asistencias")