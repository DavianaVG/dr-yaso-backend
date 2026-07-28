from datetime import date
#from typing import Optional
from pydantic import BaseModel, ConfigDict

# --- ESQUEMAS DE VOLUNTARIO ---

class VoluntarioBase(BaseModel):
    nombre: str
    apellido: str
    cedula: str

from pydantic import BaseModel
from typing import Optional

# Esquema base con los datos comunes
class VoluntarioBase(BaseModel):
    nombre: str
    apellido: str
    cedula: str
    telefono: Optional[str] = None

# Esquema para la creación (hereda de Base)
class VoluntarioCreate(VoluntarioBase):
    pass

# Esquema para responder/retornar desde la BD (incluye el id)
class Voluntario(VoluntarioBase):
    id: int

    class Config:
        from_attributes = True