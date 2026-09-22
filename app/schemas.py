from pydantic import BaseModel, field_validator

class VoluntarioBase(BaseModel):
    cedula: str
    nombre: str
    apellido: str
    stage_name: str | None = None
    email: str
    telefono: str
    activo: bool = True

    @field_validator('telefono')
    @classmethod
    def normalizar_telefono(cls, v: str) -> str:
        # Elimina espacios en blanco innecesarios
        v = v.strip()
        
        # Si el usuario ingresa 04121234567, reemplaza el '0' inicial por '+58'
        if v.startswith('0'):
            return f"+58{v[1:]}"
        # Si el usuario ingresó solo los dígitos sin el 0 inicial (ej: 4121234567)
        elif not v.startswith('+58') and len(v) == 10:
            return f"+58{v}"
        
        return v


class VoluntarioCreate(VoluntarioBase):
    pass


class VoluntarioResponse(VoluntarioBase):
    id: int

    class Config:
        from_attributes = True