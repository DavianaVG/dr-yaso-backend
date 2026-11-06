import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models import EstadoJornada, EstatusOperativo, RolEnVisita, UserRole

# ==========================================
# REGEX PATTERNS & VALIDATIONS
# ==========================================
CEDULA_PATTERN = re.compile(r"^V-\d{6,8}$", re.IGNORECASE)
NOMBRE_PATTERN = re.compile(r"^[^\W\d_]+(?:[ '-][^\W\d_]+)*$", re.UNICODE)
TELEFONO_PATTERN = re.compile(r"^\+58\d{10}$")


# ==========================================
# VOLUNTARIO
# ==========================================
class VoluntarioBase(BaseModel):
    cedula: str
    nombre: str
    apellido: str
    stage_name: str | None = None
    email: EmailStr
    telefono: str
    activo: bool = True

    @field_validator("cedula")
    @classmethod
    def validar_cedula(cls, v: str) -> str:
        v = v.strip().upper()
        if not CEDULA_PATTERN.fullmatch(v):
            raise ValueError("La cédula debe tener el formato V-12345678.")
        return v

    @field_validator("nombre", "apellido")
    @classmethod
    def validar_nombre_y_apellido(cls, v: str) -> str:
        v = v.strip()
        if not v or not NOMBRE_PATTERN.fullmatch(v):
            raise ValueError("El nombre y el apellido solo pueden contener letras, espacios, guiones o apóstrofes.")
        return v

    @field_validator("telefono")
    @classmethod
    def normalizar_y_validar_telefono(cls, v: str) -> str:
        v = v.strip()
        if v.startswith("0"):
            v = f"+58{v[1:]}"
        elif not v.startswith("+58") and len(v) == 10 and v.isdigit():
            v = f"+58{v}"

        if not TELEFONO_PATTERN.fullmatch(v):
            raise ValueError("El teléfono debe tener el formato +584241465052 o 04241465052.")
        return v


class VoluntarioCreate(VoluntarioBase):
    pass


class VoluntarioResponse(VoluntarioBase):
    id: int
    user_id: int | None = None
    estatus_operativo: EstatusOperativo

    model_config = ConfigDict(from_attributes=True)


class VoluntarioCreadoResponse(VoluntarioResponse):
    cuenta_asociada_a_coordinador: bool


class VoluntarioPerfilOut(BaseModel):
    id: int
    cedula: str
    nombre: str
    apellido: str
    stage_name: str | None = None
    email: EmailStr
    telefono: str

    model_config = ConfigDict(from_attributes=True)


class VoluntarioHistorialOut(BaseModel):
    jornada_id: int
    fecha_hora: datetime
    institucion: str
    rol: str
    estatus: EstadoJornada

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# USUARIOS & AUTENTICACIÓN
# ==========================================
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


def validar_complejidad_contrasena(value: str) -> str:
    if len(value) < 8:
        raise ValueError("La contraseña debe tener al menos 8 caracteres.")
    if not re.search(r"\d", value):
        raise ValueError("La contraseña debe contener al menos un número.")
    if not re.search(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?]", value):
        raise ValueError("La contraseña debe contener al menos un carácter especial.")
    return value


class ResetPasswordSchema(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def validate_password_complexity(cls, value: str) -> str:
        return validar_complejidad_contrasena(value)


class EstablecerContrasenaSchema(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def validate_password_complexity(cls, value: str) -> str:
        return validar_complejidad_contrasena(value)


class UserCreateSchema(BaseModel):
    email: EmailStr
    password: str
    nombre: str | None = None
    apellido: str | None = None


class UserResponseSchema(BaseModel):
    id: int
    email: EmailStr
    nombre: str | None = None
    apellido: str | None = None
    role: UserRole
    activo: bool = Field(validation_alias="is_active", serialization_alias="activo")
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


# ==========================================
# INSTITUCIÓN
# ==========================================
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


# ==========================================
# JORNADAS, ASISTENCIA E IMPACTO
# ==========================================
class JornadaCreate(BaseModel):
    fecha: str | None = None  # Formato esperado: DD/MM/YYYY
    hora: str | None = None   # Formato esperado: HH:MM
    fecha_hora: datetime | None = None
    lugar_id: int
    Pasillero_id: int | None = None
    Pasillero_coordinador_id: int | None = None
    instrucciones_convocatoria: str | None = None
    instrucciones: str | None = None

    @model_validator(mode="after")
    def validar_fecha_y_hora(self) -> "JornadaCreate":
        if self.fecha_hora is None and (self.fecha is None or self.hora is None):
            raise ValueError("Indique fecha_hora o ambos campos fecha y hora.")
        return self


class JornadaAsistenteHistoricoCreate(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    apellido: str = Field(min_length=1, max_length=100)

    @field_validator("nombre", "apellido")
    @classmethod
    def normalizar_nombre(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("El nombre y apellido del asistente son obligatorios.")
        return value


class JornadaHistoricaCreate(JornadaCreate):
    Pasillero_id: int | None = Field(default=None, gt=0)
    Pasillero_coordinador_id: int | None = Field(default=None, gt=0)
    asistentes: list[JornadaAsistenteHistoricoCreate] = Field(
        default_factory=list,
        max_length=200,
    )
    pacientes_ninos: int = Field(default=0, ge=0)
    pacientes_adultos: int = Field(default=0, ge=0)
    acompanantes: int | None = Field(default=None, ge=0)
    acompanantes_ninos: int = Field(default=0, ge=0)
    acompanantes_adultos: int = Field(default=0, ge=0)
    personal_medico: int = Field(default=0, ge=0)
    personal_enfermeria: int = Field(default=0, ge=0)
    personal_apoyo: int = Field(default=0, ge=0)
    personal_limpieza: int = Field(default=0, ge=0)
    personal_seguridad: int = Field(default=0, ge=0)
    pisos_visitados: int | None = Field(default=None, ge=0)
    emergencia_registrada: str | None = Field(default=None, max_length=2000)
    observaciones: str | None = Field(default=None, max_length=10000)
    observaciones_volcada: str | None = Field(default=None, max_length=10000)

    @model_validator(mode="after")
    def validar_pasillero(self) -> "JornadaHistoricaCreate":
        if (self.Pasillero_id is None) == (self.Pasillero_coordinador_id is None):
            raise ValueError("Indique un único pasillero voluntario o Coordinador General.")
        return self


class JornadaUpdate(BaseModel):
    fecha: str | None = None
    hora: str | None = None
    fecha_hora: datetime | None = None
    lugar_id: int | None = None
    Pasillero_id: int | None = None
    instrucciones_convocatoria: str | None = None
    instrucciones: str | None = None
    estado: EstadoJornada | None = None

    @model_validator(mode="after")
    def validar_fecha_y_hora(self) -> "JornadaUpdate":
        if (self.fecha is None) != (self.hora is None):
            raise ValueError("Para cambiar la fecha indique ambos campos fecha y hora.")
        return self


class JornadaPasilleroUpdate(BaseModel):
    pasillero_id: int | None
    pasillero_tipo: str | None = None


class PasilleroOptionOut(BaseModel):
    id: int
    tipo: str
    nombre: str
    apellido: str
    stage_name: str | None = None


class JornadaAsistenteHistoricoOut(BaseModel):
    id: int
    nombre: str
    apellido: str

    model_config = ConfigDict(from_attributes=True)


class AsistenciaItem(BaseModel):
    user_id: int
    asistio: bool = True
    rol_en_visita: RolEnVisita = RolEnVisita.VOLUNTARIO_ACOMPANANTE


class RegistrarAsistenciaBatchSchema(BaseModel):
    asistentes: list[AsistenciaItem]


class CierreJornadaSchema(BaseModel):
    beneficiarios_directos: int = 0
    beneficiarios_indirectos: int = 0
    observaciones_cierre: str | None = None


class HistorialVoluntarioItemOut(BaseModel):
    jornada_id: int
    fecha_hora: datetime
    lugar_id: int
    asistio: bool
    rol_en_visita: RolEnVisita

    model_config = ConfigDict(from_attributes=True)


class JornadaOut(BaseModel):
    id: int
    fecha_hora: datetime
    lugar_id: int
    Pasillero_id: int | None = None
    Pasillero_coordinador_id: int | None = None
    pasillero_nombre: str | None = None
    pasillero_apellido: str | None = None
    pasillero_alias: str | None = None
    estado: EstadoJornada
    instrucciones_convocatoria: str | None = None
    instrucciones: str | None = None
    comentarios_cg: str | None = None
    beneficiarios_directos: int | None = 0
    beneficiarios_indirectos: int | None = 0
    pacientes_ninos: int = 0
    pacientes_adultos: int = 0
    acompanantes: int = 0
    acompanantes_ninos: int = 0
    acompanantes_adultos: int = 0
    personal_medico: int = 0
    personal_enfermeria: int = 0
    personal_apoyo: int = 0
    personal_limpieza: int = 0
    personal_seguridad: int = 0
    pisos_visitados: int | None = None
    emergencia_registrada: str | None = None
    observaciones: str | None = None
    observaciones_volcada: str | None = None
    observaciones_cierre: str | None = None
    cerrada_el: datetime | None = None
    asistentes_historicos: list[JornadaAsistenteHistoricoOut] = Field(
        default_factory=list,
    )

    model_config = ConfigDict(from_attributes=True)


class JornadaActualizacionOut(JornadaOut):
    destinatarios_notificacion: int = 0
    errores_notificacion: int | None = None


class JornadaConvocatoriaOut(BaseModel):
    id: int
    fecha_hora: datetime
    estado: EstadoJornada
    nombre_institucion: str
    nombre_pasillero: str | None = None
    instrucciones: str | None = None
    confirmada: bool
    rechazada: bool = False


class JornadaPasilleroOut(BaseModel):
    id: int
    fecha_hora: datetime
    estado: EstadoJornada
    nombre_institucion: str


class VoluntarioConfirmadoOut(BaseModel):
    voluntario_id: int
    nombre: str
    apellido: str
    cedula: str
    stage_name: str | None = None
    asistencia_reportada: bool | None = None


class AsistenciaVoluntarioUpdate(BaseModel):
    voluntario_id: int = Field(gt=0)
    asistio: bool | None = None


class JornadaControlOut(BaseModel):
    id: int
    fecha_hora: datetime
    estado: EstadoJornada
    nombre_institucion: str
    pacientes_ninos: int
    pacientes_adultos: int
    acompanantes: int
    personal_medico: int
    personal_apoyo: int
    pisos_visitados: int | None = None
    emergencia_registrada: str | None = None
    observaciones: str | None = None
    voluntarios_confirmados: list[VoluntarioConfirmadoOut]


class JornadaInformeUpdate(BaseModel):
    pacientes_ninos: int | None = Field(default=None, ge=0)
    pacientes_adultos: int | None = Field(default=None, ge=0)
    acompanantes: int | None = Field(default=None, ge=0)
    personal_medico: int | None = Field(default=None, ge=0)
    personal_apoyo: int | None = Field(default=None, ge=0)
    pisos_visitados: int | None = Field(default=None, ge=0)
    emergencia_registrada: str | None = Field(default=None, max_length=2000)
    observaciones: str | None = Field(default=None, max_length=10000)
    asistencia_voluntarios: list[AsistenciaVoluntarioUpdate] | None = None