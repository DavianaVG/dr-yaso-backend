import secrets
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    FastAPI,
    Form,
    HTTPException,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import database, dependencies, email_service, models, schemas
from app.routers import (
    auth,
    coordinadores,
    instituciones,
    jornadas,
    reportes,
    voluntarios,
)
from app.security import create_access_token, get_password_hash, verify_password
from app.volunteer_notifications import email_apto_para_notificacion

# 3. Crear las tablas en la base de datos
models.Base.metadata.create_all(bind=database.engine)
database.ensure_schema()

# 2. Instanciar la aplicación principal
app = FastAPI(
    title="API Doctor Yaso - Sede Los Teques",
    description="Sistema automatizado para la gestión operativa e impacto social",
    version="1.0.0",
)
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@app.get("/", include_in_schema=False)
def mostrar_inicio() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/convocatorias", include_in_schema=False)
def mostrar_convocatorias() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "convocatorias.html")


@app.get("/visitas.html", include_in_schema=False)
@app.get("/frontend/visitas.html", include_in_schema=False)
def redirigir_historico_anterior() -> RedirectResponse:
    return RedirectResponse(
        "/historico.html",
        status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    )


# 3. Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 4. Crear el router con el prefijo "/api" para gestión de voluntarios y auth
router = APIRouter(prefix="/api")


@router.get("/")
def read_root():
    return {"mensaje": "API de Doctor Yaso funcionando correctamente"}


@router.get("/voluntarios", response_model=list[schemas.VoluntarioResponse])
def obtener_voluntarios(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general),
):
    voluntarios = db.query(models.Voluntario).order_by(
        models.Voluntario.id,
    ).all()
    return [
        voluntario
        for voluntario in voluntarios
        if email_apto_para_notificacion(voluntario.email)
    ]


@router.post(
    "/voluntarios",
    response_model=schemas.VoluntarioCreadoResponse,
    status_code=status.HTTP_201_CREATED,
)
def crear_voluntario(
    voluntario: schemas.VoluntarioCreate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general),
):
    voluntario_existente = db.query(models.Voluntario).filter(
        (models.Voluntario.cedula == voluntario.cedula)
        | (func.lower(models.Voluntario.email) == str(voluntario.email).lower())
        | (models.Voluntario.telefono == voluntario.telefono)
    ).first()
    usuario_existente = db.query(models.User).filter(
        func.lower(models.User.email) == str(voluntario.email).lower()
    ).first()

    if voluntario_existente:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un voluntario con esa cédula, correo o teléfono",
        )

    if usuario_existente and usuario_existente.role != models.UserRole.COORDINADOR_GENERAL:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un usuario con ese correo electrónico.",
        )
    if usuario_existente and db.query(models.Voluntario).filter(
        models.Voluntario.user_id == usuario_existente.id
    ).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ese Coordinador General ya tiene un perfil de voluntario vinculado.",
        )

    try:
        if usuario_existente is None:
            usuario_existente = models.User(
                email=str(voluntario.email),
                hashed_password=get_password_hash(secrets.token_urlsafe(32)),
                nombre=voluntario.nombre,
                apellido=voluntario.apellido,
                role=models.UserRole.VOLUNTARIO,
                is_active=False,
            )
            db.add(usuario_existente)
            db.flush()

        estatus_operativo = models.EstatusOperativo.PENDIENTE
        if usuario_existente.role == models.UserRole.COORDINADOR_GENERAL:
            estatus_operativo = (
                models.EstatusOperativo.ACTIVO
                if voluntario.activo and usuario_existente.is_active
                else models.EstatusOperativo.INACTIVO
                if not voluntario.activo
                else models.EstatusOperativo.PENDIENTE
            )
        nuevo_voluntario = models.Voluntario(
            user_id=usuario_existente.id,
            estatus_operativo=estatus_operativo,
            **voluntario.model_dump(),
        )
        db.add(nuevo_voluntario)
        db.flush()
        if usuario_existente.role == models.UserRole.VOLUNTARIO:
            token_verificacion = auth.crear_token_establecer_contrasena(
                usuario_existente
            )
            url_confirmacion = auth.crear_url_establecer_contrasena(
                token_verificacion
            )
        db.commit()
        db.refresh(nuevo_voluntario)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un usuario o voluntario con esos datos",
        )

    if usuario_existente.role == models.UserRole.VOLUNTARIO:
        try:
            email_service.enviar_correo_verificacion(
                destinatario=nuevo_voluntario.email,
                nombre=nuevo_voluntario.nombre,
                url_confirmacion=url_confirmacion,
                establecer_contrasena=True,
            )
        except email_service.EmailDeliveryError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=(
                    "El voluntario quedó registrado, pero no se pudo confirmar "
                    "el envío del correo. No lo registres de nuevo; revisa el "
                    "log del servidor y vuelve a enviar el enlace."
                ),
            ) from error

    respuesta = schemas.VoluntarioResponse.model_validate(nuevo_voluntario).model_dump()
    respuesta["cuenta_asociada_a_coordinador"] = (
        usuario_existente.role == models.UserRole.COORDINADOR_GENERAL
    )
    return respuesta


@router.post("/voluntarios/{voluntario_id}/reenviar-enlace-contrasena")
def reenviar_enlace_establecer_contrasena(
    voluntario_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general),
):
    voluntario = db.query(models.Voluntario).filter(
        models.Voluntario.id == voluntario_id,
        models.Voluntario.activo.is_(True),
        models.Voluntario.estatus_operativo == models.EstatusOperativo.PENDIENTE,
    ).first()
    if voluntario is None or voluntario.user_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró un voluntario pendiente con una cuenta vinculada.",
        )

    usuario = db.query(models.User).filter(
        models.User.id == voluntario.user_id,
        models.User.email == voluntario.email,
        models.User.role == models.UserRole.VOLUNTARIO,
        models.User.is_active.is_(False),
    ).first()
    if usuario is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La cuenta no está pendiente de activar o no coincide con el correo del voluntario.",
        )

    token = auth.crear_token_establecer_contrasena(usuario)
    url_confirmacion = auth.crear_url_establecer_contrasena(token)
    try:
        email_service.enviar_correo_verificacion(
            destinatario=voluntario.email,
            nombre=voluntario.nombre,
            url_confirmacion=url_confirmacion,
            establecer_contrasena=True,
        )
    except email_service.EmailDeliveryError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "No se pudo confirmar el envío del enlace. Revisa el log del "
                "servidor y la configuración SMTP."
            ),
        ) from error
    db.commit()
    return {"message": "Se envió un nuevo enlace para crear la contraseña."}


@router.put("/voluntarios/{voluntario_id}", response_model=schemas.VoluntarioResponse)
def actualizar_voluntario(
    voluntario_id: int,
    datos: schemas.VoluntarioCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general),
):
    voluntario_db = db.query(models.Voluntario).filter(models.Voluntario.id == voluntario_id).first()

    if not voluntario_db:
        raise HTTPException(status_code=404, detail="Voluntario no encontrado")

    valores = datos.model_dump()
    email_actualizado = (
        str(valores["email"]).lower() != voluntario_db.email.lower()
    )
    criterios_duplicados = [
        models.Voluntario.cedula == valores["cedula"],
        models.Voluntario.telefono == valores["telefono"],
    ]
    if email_actualizado:
        criterios_duplicados.append(
            func.lower(models.Voluntario.email)
            == str(valores["email"]).lower()
        )

    otro_voluntario = db.query(models.Voluntario).filter(
        models.Voluntario.id != voluntario_id,
        or_(*criterios_duplicados),
    ).first()
    if otro_voluntario:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe otro voluntario con esa cédula, correo o teléfono.",
        )

    usuario_vinculado = None
    if voluntario_db.user_id is not None:
        usuario_vinculado = db.query(models.User).filter(
            models.User.id == voluntario_db.user_id
        ).first()
    if (
        usuario_vinculado
        and usuario_vinculado.role == models.UserRole.COORDINADOR_GENERAL
        and email_actualizado
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El correo del perfil de voluntario vinculado al CG no se puede cambiar desde aquí.",
        )

    usuario_correo = db.query(models.User).filter(
        func.lower(models.User.email) == str(valores["email"]).lower()
    ).first()
    vincular_coordinador = (
        usuario_correo is not None
        and usuario_correo.role == models.UserRole.COORDINADOR_GENERAL
        and usuario_correo.id != voluntario_db.user_id
    )
    if usuario_correo and usuario_correo.id != voluntario_db.user_id:
        if not vincular_coordinador:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya existe un usuario con ese correo electrónico.",
            )
        if usuario_vinculado is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Este voluntario ya tiene otra cuenta vinculada y no se puede reemplazar automáticamente.",
            )
        if db.query(models.Voluntario).filter(
            models.Voluntario.user_id == usuario_correo.id
        ).first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ese Coordinador General ya tiene un perfil de voluntario vinculado.",
            )

    try:
        for clave, valor in valores.items():
            setattr(voluntario_db, clave, valor)

        usuario = usuario_vinculado
        crear_cuenta_para_cambio_correo = False
        if vincular_coordinador and usuario_correo:
            usuario = usuario_correo
            voluntario_db.user_id = usuario.id
        elif usuario is None and email_actualizado and datos.activo:
            usuario = models.User(
                email=str(valores["email"]),
                hashed_password=get_password_hash(secrets.token_urlsafe(32)),
                nombre=valores["nombre"],
                apellido=valores["apellido"],
                role=models.UserRole.VOLUNTARIO,
                is_active=False,
            )
            db.add(usuario)
            db.flush()
            voluntario_db.user_id = usuario.id
            crear_cuenta_para_cambio_correo = True

        if usuario and usuario.role == models.UserRole.VOLUNTARIO:
            usuario.email = str(valores["email"])
            usuario.nombre = valores["nombre"]
            usuario.apellido = valores["apellido"]
            if email_actualizado:
                usuario.is_active = False
                voluntario_db.estatus_operativo = models.EstatusOperativo.PENDIENTE

        if not datos.activo:
            voluntario_db.estatus_operativo = models.EstatusOperativo.INACTIVO
        elif email_actualizado and usuario and usuario.role == models.UserRole.VOLUNTARIO:
            voluntario_db.estatus_operativo = models.EstatusOperativo.PENDIENTE
        elif usuario is None or usuario.is_active:
            voluntario_db.estatus_operativo = models.EstatusOperativo.ACTIVO
        else:
            voluntario_db.estatus_operativo = models.EstatusOperativo.PENDIENTE

        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un voluntario o usuario con esos datos.",
        )

    db.refresh(voluntario_db)
    if (
        email_actualizado
        and usuario
        and usuario.role == models.UserRole.VOLUNTARIO
    ):
        if crear_cuenta_para_cambio_correo:
            token_verificacion = auth.crear_token_establecer_contrasena(usuario)
            url_confirmacion = auth.crear_url_establecer_contrasena(
                token_verificacion
            )
        else:
            token_verificacion = auth.crear_token_verificacion_correo(usuario)
            url_confirmacion = auth.crear_url_confirmacion_correo(
                token_verificacion
            )
        db.commit()
        background_tasks.add_task(
            email_service.enviar_correo_verificacion,
            destinatario=usuario.email,
            nombre=usuario.nombre or usuario.email,
            url_confirmacion=url_confirmacion,
            establecer_contrasena=crear_cuenta_para_cambio_correo,
        )
    return voluntario_db


@router.delete("/voluntarios/{voluntario_id}")
def eliminar_voluntario(
    voluntario_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general),
):
    voluntario_db = db.query(models.Voluntario).filter(models.Voluntario.id == voluntario_id).first()

    if not voluntario_db:
        raise HTTPException(status_code=404, detail="Voluntario no encontrado")

    user_id = voluntario_db.user_id
    try:
        db.delete(voluntario_db)
        db.flush()
        if user_id is not None:
            usuario = db.query(models.User).filter(
                models.User.id == user_id
            ).first()
            if usuario and usuario.role == models.UserRole.VOLUNTARIO:
                db.delete(usuario)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {"mensaje": "Voluntario y datos asociados eliminados correctamente"}


@router.post(
    "/auth/register",
    response_model=schemas.UserOut,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    user_data: schemas.UserCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(database.get_db),
):
    existing_user = db.query(models.User).filter(
        func.lower(models.User.email) == str(user_data.email).lower()
    ).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El correo electrónico ya está registrado.",
        )

    new_user = models.User(
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
        role=user_data.role,
        is_active=user_data.role != models.UserRole.VOLUNTARIO,
    )
    db.add(new_user)
    db.flush()
    verification_task = None
    if user_data.role == models.UserRole.VOLUNTARIO:
        token_verificacion = auth.crear_token_verificacion_correo(new_user)
        verification_task = (
            new_user.email,
            new_user.nombre or new_user.email,
            auth.crear_url_confirmacion_correo(token_verificacion),
        )
    db.commit()
    db.refresh(new_user)
    if verification_task:
        background_tasks.add_task(
            email_service.enviar_correo_verificacion,
            destinatario=verification_task[0],
            nombre=verification_task[1],
            url_confirmacion=verification_task[2],
        )
    return new_user


@router.post("/auth/login", response_model=schemas.Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    verification_token: str | None = Form(default=None),
    db: Session = Depends(database.get_db),
):
    user = db.query(models.User).filter(
        func.lower(models.User.email) == form_data.username.strip().lower()
    ).first()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if verification_token:
        token_user_id, token_email, token_id = (
            auth.decodificar_token_verificacion_correo(verification_token)
        )
        if (
            user.id != token_user_id
            or user.email != token_email
            or user.role != models.UserRole.VOLUNTARIO
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes permisos para confirmar esta cuenta.",
            )

        volunteer = db.query(models.Voluntario).filter(
            models.Voluntario.user_id == user.id,
        ).first()
        if volunteer and (
            not volunteer.activo
            or volunteer.estatus_operativo != models.EstatusOperativo.PENDIENTE
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="La cuenta ya no está pendiente de confirmación.",
            )

        token_state = models.User.email_verification_token_id == token_id
        if user.email_verification_token_id is None:
            token_state = or_(
                token_state,
                models.User.email_verification_token_id.is_(None),
            )
        updated_users = db.query(models.User).filter(
            models.User.id == user.id,
            models.User.is_active.is_(False),
            token_state,
        ).update(
            {
                models.User.is_active: True,
                models.User.email_verification_token_id: f"used:{token_id}",
            },
            synchronize_session=False,
        )
        if updated_users != 1:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El enlace de confirmación no es válido o ya fue utilizado.",
            )
        user.is_active = True
        user.email_verification_token_id = f"used:{token_id}"
        if volunteer:
            volunteer.estatus_operativo = models.EstatusOperativo.ACTIVO
        db.commit()

    if not user.is_active:
        if user.role == models.UserRole.VOLUNTARIO:
            voluntario = db.query(models.Voluntario).filter(
                models.Voluntario.user_id == user.id,
            ).first()
            if (
                voluntario is None
                or voluntario.estatus_operativo == models.EstatusOperativo.PENDIENTE
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Confirma tu correo electrónico antes de iniciar sesión.",
                )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuario inactivo",
        )

    access_token = create_access_token(
        data={"sub": user.email, "role": user.role.value}
    )
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "role": user.role,
    }


@router.post("/auth/refresh", response_model=schemas.Token)
def refrescar_sesion(
    current_user: models.User = Depends(dependencies.get_current_user),
):
    access_token = create_access_token(
        data={"sub": current_user.email, "role": current_user.role.value}
    )
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "role": current_user.role,
    }


# 5. Registrar los routers en la aplicación FastAPI
app.include_router(router)
app.include_router(auth.router)
app.include_router(coordinadores.router)
app.include_router(instituciones.router)
app.include_router(jornadas.router)
app.include_router(voluntarios.router)
app.include_router(voluntarios.historial_router)
app.include_router(reportes.router)
app.mount(
    "/",
    StaticFiles(directory=FRONTEND_DIR, html=True),
    name="frontend",
)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )