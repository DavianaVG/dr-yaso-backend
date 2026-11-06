import enum
from datetime import UTC, datetime
from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship, synonym

from app.database import Base


# ==========================================
# ENUMS
# ==========================================
class UserRole(str, enum.Enum):
    COORDINADOR_GENERAL = "coordinador_general"
    VOLUNTARIO = "voluntario"


class EstatusOperativo(str, enum.Enum):
    PENDIENTE = "Pendiente"
    ACTIVO = "Activo"
    INACTIVO = "Inactivo"


class EstadoJornada(str, enum.Enum):
    PROGRAMADA = "programada"
    POSPUESTA = "pospuesta"
    CANCELADA = "cancelada"
    COMPLETADA = "realizada"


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
    email_verification_token_id = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(UTC), nullable=False)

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
    estatus_operativo = Column(
        Enum(
            EstatusOperativo,
            values_callable=lambda estados: [estado.value for estado in estados],
        ),
        default=EstatusOperativo.PENDIENTE,
        server_default=EstatusOperativo.PENDIENTE.value,
        nullable=False,
    )

    # Relaciones
    user = relationship("User", back_populates="voluntario")
    jornadas_coordinadas = relationship("Jornada", back_populates="coordinador_visita")
    confirmaciones_jornada = relationship("JornadaAsistencia", back_populates="voluntario")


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
    Pasillero_id = Column(Integer, ForeignKey("voluntarios.id"), nullable=True)
    Pasillero_coordinador_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    pasillero_nombre = Column(String(100), nullable=True)
    pasillero_apellido = Column(String(100), nullable=True)
    pasillero_alias = Column(String(100), nullable=True)
    estado = Column(Enum(EstadoJornada), default=EstadoJornada.PROGRAMADA, nullable=False)
    instrucciones_convocatoria = Column(Text, nullable=True)
    instrucciones = synonym("instrucciones_convocatoria")
    comentarios_cg = Column(Text, nullable=True)

    # Métricas de Cierre e Impacto
    beneficiarios_directos = Column(Integer, default=0)
    beneficiarios_indirectos = Column(Integer, default=0)
    pacientes_ninos = Column(Integer, nullable=False, default=0)
    pacientes_adultos = Column(Integer, nullable=False, default=0)
    acompanantes = Column(Integer, nullable=False, default=0)
    acompanantes_ninos = Column(Integer, nullable=False, default=0)
    acompanantes_adultos = Column(Integer, nullable=False, default=0)
    personal_medico = Column(Integer, nullable=False, default=0)
    personal_enfermeria = Column(Integer, nullable=False, default=0)
    personal_apoyo = Column(Integer, nullable=False, default=0)
    personal_limpieza = Column(Integer, nullable=False, default=0)
    personal_seguridad = Column(Integer, nullable=False, default=0)
    pisos_visitados = Column(Integer, nullable=True)
    emergencia_registrada = Column(Text, nullable=True)
    observaciones = Column(Text, nullable=True)
    observaciones_volcada = Column(Text, nullable=True)
    observaciones_cierre = Column(Text, nullable=True)
    cerrada_el = Column(DateTime, nullable=True)

    # Relaciones
    institucion = relationship("Institucion", back_populates="jornadas")
    coordinador_visita = relationship("Voluntario", back_populates="jornadas_coordinadas")
    coordinador_pasillero = relationship("User", foreign_keys=[Pasillero_coordinador_id])
    asistencias = relationship("JornadaAsistencia", back_populates="jornada", cascade="all, delete-orphan")
    asistentes_historicos = relationship(
        "JornadaAsistente",
        back_populates="jornada",
        cascade="all, delete-orphan",
    )


class JornadaAsistente(Base):
    __tablename__ = "jornada_asistentes"

    id = Column(Integer, primary_key=True, index=True)
    jornada_id = Column(
        Integer,
        ForeignKey("jornadas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    nombre = Column(String(100), nullable=False)
    apellido = Column(String(100), nullable=False)

    jornada = relationship("Jornada", back_populates="asistentes_historicos")


class JornadaAsistencia(Base):
    __tablename__ = "jornada_asistencias"
    __table_args__ = (
        UniqueConstraint("jornada_id", "voluntario_id", name="uq_jornada_voluntario"),
    )

    id = Column(Integer, primary_key=True, index=True)
    jornada_id = Column(Integer, ForeignKey("jornadas.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    voluntario_id = Column(Integer, ForeignKey("voluntarios.id", ondelete="CASCADE"), nullable=True)
    asistio = Column(Boolean, default=True)
    asistencia_reportada = Column(Boolean, nullable=True)
    rol_en_visita = Column(Enum(RolEnVisita), default=RolEnVisita.VOLUNTARIO_ACOMPANANTE, nullable=False)
    registrado_el = Column(DateTime, default=lambda: datetime.now(UTC))

    # Relaciones
    jornada = relationship("Jornada", back_populates="asistencias")
    user = relationship("User", back_populates="asistencias")
    voluntario = relationship("Voluntario", back_populates="confirmaciones_jornada")