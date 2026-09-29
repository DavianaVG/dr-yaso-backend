import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models import AttendanceStatus, EstadoJornada, UserRole, VisitStatus


CEDULA_PATTERN = re.compile(r'^V-\d{6,8}$', re.IGNORECASE)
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
            raise ValueError('La cédula debe tener el formato V-12345678.')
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
    user_id: int | None = None

    model_config = ConfigDict(from_attributes=True)


class VoluntarioCreatedResponse(VoluntarioResponse):
    temp_password: str


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    role: UserRole = UserRole.VOLUNTARIO


class UserOut(BaseModel):
    id: int
    email: EmailStr
    role: UserRole
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str
    role: UserRole


class TokenData(BaseModel):
    email: str | None = None
    role: str | None = None


class ChangePasswordSchema(BaseModel):
    old_password: str
    new_password: str


class ForgotPasswordRequestSchema(BaseModel):
    email: EmailStr


class ResetPasswordSchema(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def validate_password_complexity(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("La contraseña debe tener al menos 8 caracteres.")
        if not re.search(r"\d", value):
            raise ValueError("La contraseña debe contener al menos un número.")
        if not re.search(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?]", value):
            raise ValueError("La contraseña debe contener al menos un carácter especial.")
        return value


class UserCreateSchema(BaseModel):
    email: EmailStr
    password: str
    nombre: str | None = None
    apellido: str | None = None


class UserUpdateSchema(BaseModel):
    email: EmailStr | None = None
    nombre: str | None = None
    apellido: str | None = None
    activo: bool | None = None


class UserResponseSchema(BaseModel):
    id: int
    email: EmailStr
    nombre: str | None = None
    apellido: str | None = None
    role: UserRole
    activo: bool = Field(validation_alias="is_active", serialization_alias="activo")
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

class InstitucionCreate(BaseModel):
    nombre_lugar: str = Field(min_length=1, max_length=200)
    direccion: str | None = Field(default=None, max_length=300)

    @field_validator("nombre_lugar")
    @classmethod
    def normalizar_nombre_lugar(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("El nombre del lugar es obligatorio.")
        return value

    @field_validator("direccion")
    @classmethod
    def normalizar_direccion(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class InstitucionOut(BaseModel):
    id: int
    nombre_lugar: str
    direccion: str | None = None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class JornadaCreate(BaseModel):
    fecha_hora: datetime
    lugar_id: int
    coordinador_visita_id: int
    instrucciones_convocatoria: str | None = None


class JornadaOut(BaseModel):
    id: int
    fecha_hora: datetime
    lugar_id: int
    coordinador_visita_id: int
    estado: EstadoJornada
    instrucciones_convocatoria: str | None = None
    comentarios_cg: str | None = None
    personas_impactadas: int | None = None

    model_config = ConfigDict(from_attributes=True)

class AttendanceCreate(BaseModel):
    voluntario_id: int
    status: AttendanceStatus = AttendanceStatus.PRESENT
    notes: str | None = None


class AttendanceOut(BaseModel):
    id: int
    visit_id: int
    voluntario_id: int
    status: AttendanceStatus
    notes: str | None = None

    model_config = ConfigDict(from_attributes=True)


class VisitBase(BaseModel):
    title: str
    location: str
    scheduled_at: datetime
    description: str | None = None


class VisitCreate(VisitBase):
    pass


class VisitUpdate(BaseModel):
    title: str | None = None
    location: str | None = None
    scheduled_at: datetime | None = None
    description: str | None = None
    status: VisitStatus | None = None
    closing_notes: str | None = None


class VisitClose(BaseModel):
    closing_notes: str | None = None


class VisitOut(VisitBase):
    id: int
    status: VisitStatus
    closing_notes: str | None = None
    created_at: datetime
    attendances: list[AttendanceOut] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)