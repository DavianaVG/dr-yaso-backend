from datetime import date
from typing import Optional
from pydantic import BaseModel, ConfigDict

# --- ESQUEMAS DE VOLUNTARIO ---

class VoluntarioBase(BaseModel):
    nombre: str
    apellido: str
    cedula: str

class VoluntarioCreate(VoluntarioBase):
    pass

class VoluntarioResponse(VoluntarioBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

# --- ESQUEMAS DE VISITA (Usando sintaxis moderna list[]) ---

class VisitaBase(BaseModel):
    institucion_visitada: str
    fecha: date
    personas_impactadas_directas: int = 0
    personas_impactadas_indirectas: int = 0
    pasillero_id: int

class VisitaCreate(VisitaBase):
    # Aquí indicamos que al crear una visita enviamos una lista de IDs de voluntarios
    voluntarios_ids: list[int] = []

class VisitaResponse(VisitaBase):
    id: int
    # Lista de voluntarios asociados a la visita usando la palabra reservada list[]
    voluntarios: list[VoluntarioResponse] = []
    
    model_config = ConfigDict(from_attributes=True)