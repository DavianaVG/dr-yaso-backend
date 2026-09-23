import re

from pydantic import BaseModel, EmailStr, field_validator

from app.models import UserRole


CEDULA_PATTERN = re.compile(r'^[VEJ]-\d{6,8}$', re.IGNORECASE)
NOMBRE_PATTERN = re.compile(r"^[^\W\d_]+(?:[ '-][^\W\d_]+)*$", re.UNICODE)
TELEFONO_PATTERN = re.compile(r'^\+58\d{10}$')

class VoluntarioBase(BaseModel):
    cedula: str
    nombre: str
    apellido: str
    stage_name: str | None = None
    email: EmailStr
    telefono: str
    activo: bool = True

    @field_validator('cedula')
    @classmethod
    def validar_cedula(cls, v: str) -> str:
        v = v.strip().upper()
        if not CEDULA_PATTERN.fullmatch(v):
            raise ValueError('La cédula debe tener el formato V-12345678, E-12345678 o J-12345678.')
        return v

    @field_validator('nombre', 'apellido')
    @classmethod
    def validar_nombre_y_apellido(cls, v: str) -> str:
        v = v.strip()
        if not v or not NOMBRE_PATTERN.fullmatch(v):
            raise ValueError('El nombre y el apellido solo pueden contener letras, espacios, guiones o apóstrofes.')
        return v

    @field_validator('telefono')
    @classmethod
    def normalizar_y_validar_telefono(cls, v: str) -> str:
        v = v.strip()

        if v.startswith('0'):
            v = f'+58{v[1:]}'
        elif not v.startswith('+58') and len(v) == 10 and v.isdigit():
            v = f'+58{v}'

        if not TELEFONO_PATTERN.fullmatch(v):
            raise ValueError('El teléfono debe tener el formato +584241465052 o 04241465052.')
        return v


class VoluntarioCreate(VoluntarioBase):
    pass


class VoluntarioResponse(VoluntarioBase):
    id: int

    class Config:
        from_attributes = True


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    role: UserRole = UserRole.VOLUNTARIO


class UserOut(BaseModel):
    id: int
    email: EmailStr
    role: UserRole
    is_active: bool

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str
    role: UserRole


class TokenData(BaseModel):
    email: str | None = None
    role: str | None = None