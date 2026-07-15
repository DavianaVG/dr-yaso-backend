from sqlalchemy import Column, Integer, String, Date, ForeignKey, Table
from sqlalchemy.orm import relationship
# Importamos la Base única de tu base de datos
from app.database import Base

# 1. TABLA INTERMEDIA: Relación Muchos a Muchos entre Voluntarios y Visitas
voluntario_visita = Table(
    "voluntario_visita",
    Base.metadata,
    Column("voluntario_id", Integer, ForeignKey("voluntarios.id", ondelete="CASCADE"), primary_key=True),
    Column("visita_id", Integer, ForeignKey("visitas.id", ondelete="CASCADE"), primary_key=True)
)

# 2. MODELO: Pasillero (Coordinador de guardia a cargo)
class Pasillero(Base):
    __tablename__ = "pasilleros"

    id = Column(Integer, primary_key=True, index=True)
    cedula = Column(String(20), unique=True, nullable=False, index=True)
    nombre = Column(String(100), nullable=False)
    apellido = Column(String(100), nullable=False)

    # Relación uno a muchos: un pasillero puede estar a cargo de muchas visitas (guardias)
    visitas = relationship("Visita", back_populates="pasillero")


# 3. MODELO: Voluntario (Clown de Hospital)
class Voluntario(Base):
    __tablename__ = "voluntarios"

    id = Column(Integer, primary_key=True, index=True)
    cedula = Column(String(20), unique=True, nullable=False, index=True)
    nombre = Column(String(100), nullable=False)
    apellido = Column(String(100), nullable=False)

    # Relación muchos a muchos con Visitas (usando la tabla asociativa voluntario_visita)
    visitas = relationship(
        "Visita",
        secondary=voluntario_visita,
        back_populates="voluntarios"
    )


# 4. MODELO: Visita (Guardia en la Institución / Reporte de Impacto)
class Visita(Base):
    __tablename__ = "visitas"

    id = Column(Integer, primary_key=True, index=True)
    institucion_visited = Column(String(255), nullable=False)
    fecha = Column(Date, nullable=False)

    # Llave foránea que asocia la visita con el Pasillero que estuvo a cargo
    pasillero_id = Column(Integer, ForeignKey("pasilleros.id", ondelete="RESTRICT"), nullable=False)

    # Campos cuantitativos para medir el impacto social de la actividad
    personas_impactadas_directas = Column(Integer, default=0, nullable=False)
    personas_impactadas_indirectas = Column(Integer, default=0, nullable=False)

    # Relación inversa con Pasillero
    pasillero = relationship("Pasillero", back_populates="visitas")

    # Relación inversa muchos a muchos con Voluntario
    voluntarios = relationship(
        "Voluntario",
        secondary=voluntario_visita,
        back_populates="visitas"
    )