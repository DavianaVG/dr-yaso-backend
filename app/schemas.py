from pydantic import BaseModel, EmailStr
from typing import Optional

class VoluntarioBase(BaseModel):
    nombre: str
    apellido: str
    cedula: str
    stage_name: Optional[str] = None
    email: EmailStr

class VoluntarioCreate(VoluntarioBase):
    pass

class VoluntarioResponse(VoluntarioBase):
    id: int

    class Config:
        from_attributes = True