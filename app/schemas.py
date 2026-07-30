# schemas.py
from pydantic import BaseModel


class VoluntarioBase(BaseModel):
    cedula: str
    nombre: str
    apellido: str
    stage_name: str|None = None
    email: str
    telefono: str
    activo: bool = True  # Campo activo con True por defecto

class VoluntarioCreate(VoluntarioBase):
    pass

class VoluntarioResponse(VoluntarioBase):
    id: int

    class Config:
        from_attributes = True