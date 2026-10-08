import secrets
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from fastapi.security import OAuth2PasswordRequestForm
from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app import database, dependencies, models, schemas
from app.routers import auth, coordinadores, instituciones, jornadas, voluntarios
from app.security import create_access_token, get_password_hash, verify_password

# 1. Instanciar FastAPI
app = FastAPI(
    title="API Dr. Yaso - Sede Los Teques",
    description="Sistema automatizado para la gestión operativa e impacto",
)

# Configurar middleware de CORS (si lo utilizas en tu aplicación)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. Incluir los routers
app.include_router(auth.router)
app.include_router(coordinadores.router)
app.include_router(instituciones.router)
app.include_router(jornadas.router)
app.include_router(voluntarios.router)

# 3. Crear las tablas en la base de datos
models.Base.metadata.create_all(bind=database.engine)
database.ensure_schema()

# 2. Instanciar la aplicación principal
app = FastAPI(
    title="API Dr. Yaso - Sede Los Teques",
    description="Sistema automatizado para la gestión operativa e impacto social",
    version="1.0.0",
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
    return {"mensaje": "API de Dr. Yaso funcionando correctamente"}


@router.get("/voluntarios", response_model=list[schemas.VoluntarioResponse])
def obtener_voluntarios(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general),
):
    voluntarios = db.query(models.Voluntario).all()
    return voluntarios


@router.post(
    "/voluntarios",
    response_model=schemas.VoluntarioCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
def crear_voluntario(
    voluntario: schemas.VoluntarioCreate,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general),
):
    voluntario_existente = db.query(models.Voluntario).filter(
        (models.Voluntario.cedula == voluntario.cedula)
        | (models.Voluntario.email == voluntario.email)
        | (models.Voluntario.telefono == voluntario.telefono)
    ).first()
    usuario_existente = db.query(models.User).filter(
        models.User.email == voluntario.email
    ).first()

    if voluntario_existente or usuario_existente:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un voluntario con esa cédula, correo o teléfono",
        )

    temp_password = f"Yaso#{secrets.token_hex(3)}1"
    nuevo_usuario = models.User(
        email=str(voluntario.email),
        hashed_password=get_password_hash(temp_password),
        nombre=voluntario.nombre,
        apellido=voluntario.apellido,
        role=models.UserRole.VOLUNTARIO,
    )
    db.add(nuevo_usuario)

    try:
        db.flush()
        nuevo_voluntario = models.Voluntario(
            user_id=nuevo_usuario.id,
            **voluntario.model_dump(),
        )
        db.add(nuevo_voluntario)
        db.commit()
        db.refresh(nuevo_voluntario)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un usuario o voluntario con esos datos",
        )

    return {
        **schemas.VoluntarioResponse.model_validate(nuevo_voluntario).model_dump(),
        "temp_password": temp_password,
    }


@router.put("/voluntarios/{voluntario_id}", response_model=schemas.VoluntarioResponse)
def actualizar_voluntario(
    voluntario_id: int,
    datos: schemas.VoluntarioCreate,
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
            models.Voluntario.email == str(valores["email"]),
            models.Voluntario.telefono == valores["telefono"],
        ),
    ).first()
    if otro_voluntario:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe otro voluntario con esa cédula, correo o teléfono.",
        )

    otro_usuario = db.query(models.User).filter(
        models.User.email == str(valores["email"]),
        models.User.id != (voluntario_db.user_id or -1),
    ).first()
    if otro_usuario:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un usuario con ese correo electrónico.",
        )

    try:
        for clave, valor in valores.items():
            setattr(voluntario_db, clave, valor)

        if voluntario_db.user_id is not None:
            usuario = db.query(models.User).filter(
                models.User.id == voluntario_db.user_id
            ).first()
            if usuario:
                usuario.email = str(valores["email"])
                usuario.nombre = valores["nombre"]
                usuario.apellido = valores["apellido"]

        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un voluntario o usuario con esos datos.",
        )

    db.refresh(voluntario_db)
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
def register_user(user_data: schemas.UserCreate, db: Session = Depends(database.get_db)):
    existing_user = db.query(models.User).filter(
        models.User.email == user_data.email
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
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@router.post("/auth/login", response_model=schemas.Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(database.get_db),
):
    user = db.query(models.User).filter(
        models.User.email == form_data.username
    ).first()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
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