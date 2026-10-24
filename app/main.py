import secrets
from pathlib import Path
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from fastapi.security import OAuth2PasswordRequestForm
from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, Form, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app import database, dependencies, email_service, models, schemas
from app.volunteer_notifications import email_apto_para_notificacion
from app.routers import auth, coordinadores, instituciones, jornadas, voluntarios, reportes
from app.security import create_access_token, get_password_hash, verify_password

# 3. Crear las tablas en la base de datos
models.Base.metadata.create_all(bind=database.engine)
database.ensure_schema()

# 2. Instanciar la aplicación principal
app = FastAPI(
    title="API Dr. Yaso - Sede Los Teques",
    description="Sistema automatizado para la gestión operativa e impacto social",
    version="1.0.0",
)
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@app.get("/convocatorias", include_in_schema=False)
def mostrar_convocatorias() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "convocatorias.html")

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
    return {"mensaje": "API de Dr. Yaso funcionando correctamente"}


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
    response_model=schemas.VoluntarioResponse,
    status_code=status.HTTP_201_CREATED,
)
def crear_voluntario(
    voluntario: schemas.VoluntarioCreate,
    background_tasks: BackgroundTasks,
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

    if voluntario_existente or usuario_existente:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un voluntario con esa cédula, correo o teléfono",
        )

    nuevo_usuario = models.User(
        email=str(voluntario.email),
        hashed_password=get_password_hash(secrets.token_urlsafe(32)),
        nombre=voluntario.nombre,
        apellido=voluntario.apellido,
        role=models.UserRole.VOLUNTARIO,
        is_active=False,
    )
    db.add(nuevo_usuario)

    try:
        db.flush()
        nuevo_voluntario = models.Voluntario(
            user_id=nuevo_usuario.id,
            estatus_operativo=models.EstatusOperativo.PENDIENTE,
            **voluntario.model_dump(),
        )
        db.add(nuevo_voluntario)
        db.flush()
        token_verificacion = auth.crear_token_establecer_contrasena(nuevo_usuario)
        url_confirmacion = auth.crear_url_establecer_contrasena(token_verificacion)
        background_tasks.add_task(
            email_service.enviar_correo_verificacion,
            destinatario=nuevo_voluntario.email,
            nombre=nuevo_voluntario.nombre,
            url_confirmacion=url_confirmacion,
            establecer_contrasena=True,
        )
        db.commit()
        db.refresh(nuevo_voluntario)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un usuario o voluntario con esos datos",
        )

    return nuevo_voluntario


@router.post("/voluntarios/{voluntario_id}/reenviar-enlace-contrasena")
def reenviar_enlace_establecer_contrasena(
    voluntario_id: int,
    background_tasks: BackgroundTasks,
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
    db.commit()
    background_tasks.add_task(
        email_service.enviar_correo_verificacion,
        destinatario=voluntario.email,
        nombre=voluntario.nombre,
        url_confirmacion=url_confirmacion,
        establecer_contrasena=True,
    )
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
    otro_voluntario = db.query(models.Voluntario).filter(
        models.Voluntario.id != voluntario_id,
        or_(
            models.Voluntario.cedula == valores["cedula"],
            func.lower(models.Voluntario.email)
            == str(valores["email"]).lower(),
            models.Voluntario.telefono == valores["telefono"],
        ),
    ).first()
    if otro_voluntario:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe otro voluntario con esa cédula, correo o teléfono.",
        )

    otro_usuario = db.query(models.User).filter(
        func.lower(models.User.email) == str(valores["email"]).lower(),
        models.User.id != (voluntario_db.user_id or -1),
    ).first()
    if otro_usuario:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un usuario con ese correo electrónico.",
        )

    email_actualizado = (
        str(valores["email"]).lower() != voluntario_db.email.lower()
    )
    try:
        for clave, valor in valores.items():
            setattr(voluntario_db, clave, valor)

        usuario = None
        if voluntario_db.user_id is not None:
            usuario = db.query(models.User).filter(
                models.User.id == voluntario_db.user_id
            ).first()
            if usuario:
                usuario.email = str(valores["email"])
                usuario.nombre = valores["nombre"]
                usuario.apellido = valores["apellido"]
                if email_actualizado:
                    usuario.is_active = False
                    voluntario_db.estatus_operativo = models.EstatusOperativo.PENDIENTE

        if not datos.activo:
            voluntario_db.estatus_operativo = models.EstatusOperativo.INACTIVO
        elif usuario and usuario.is_active:
            voluntario_db.estatus_operativo = models.EstatusOperativo.ACTIVO
        elif usuario and voluntario_db.estatus_operativo != models.EstatusOperativo.INACTIVO:
            voluntario_db.estatus_operativo = models.EstatusOperativo.PENDIENTE

        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un voluntario o usuario con esos datos.",
        )

    db.refresh(voluntario_db)
    if email_actualizado and usuario:
        token_verificacion = auth.crear_token_verificacion_correo(
            usuario,
        )
        db.commit()
        background_tasks.add_task(
            email_service.enviar_correo_verificacion,
            destinatario=usuario.email,
            nombre=usuario.nombre or usuario.email,
            url_confirmacion=auth.crear_url_confirmacion_correo(token_verificacion),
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
            db.query(models.User).filter(models.User.id == user_id).delete(
                synchronize_session=False
            )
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