from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app import database, models, schemas

# 1. Crear las tablas en la base de datos
models.Base.metadata.create_all(bind=database.engine)

# 2. Instanciar la aplicación principal
app = FastAPI(
    title="API Dr. Yaso - Sede Los Teques",
    description="Sistema automatizado para la gestión operativa e impacto social",
    version="1.0.0"
)

# 3. Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 4. Crear el router con el prefijo "/api"
router = APIRouter(prefix="/api")

# 5. Definir tus endpoints usando 'router' en lugar de 'app'

@router.get("/")
def read_root():
    return {"mensaje": "API de Dr. Yaso funcionando correctamente"}

@router.get("/voluntarios", response_model=list[schemas.VoluntarioResponse])
def obtener_voluntarios(db: Session = Depends(database.get_db)):
    voluntarios = db.query(models.Voluntario).all()
    return voluntarios

@router.post("/voluntarios", response_model=schemas.VoluntarioResponse)
def crear_voluntario(voluntario: schemas.VoluntarioCreate, db: Session = Depends(database.get_db)):
    nuevo_voluntario = models.Voluntario(**voluntario.model_dump())
    db.add(nuevo_voluntario)
    db.commit()
    db.refresh(nuevo_voluntario)
    return nuevo_voluntario

@router.put("/voluntarios/{voluntario_id}", response_model=schemas.VoluntarioResponse)
def actualizar_voluntario(voluntario_id: int, datos: schemas.VoluntarioCreate, db: Session = Depends(database.get_db)):
    voluntario_db = db.query(models.Voluntario).filter(models.Voluntario.id == voluntario_id).first()
    
    if not voluntario_db:
        raise HTTPException(status_code=404, detail="Voluntario no encontrado")

    for clave, valor in datos.model_dump().items():
        setattr(voluntario_db, clave, valor)

    db.commit()
    db.refresh(voluntario_db)
    return voluntario_db

@router.delete("/voluntarios/{voluntario_id}")
def eliminar_voluntario(voluntario_id: int, db: Session = Depends(database.get_db)):
    voluntario_db = db.query(models.Voluntario).filter(models.Voluntario.id == voluntario_id).first()

    if not voluntario_db:
        raise HTTPException(status_code=404, detail="Voluntario no encontrado")

    db.delete(voluntario_db)
    db.commit()
    return {"mensaje": "Voluntario eliminado correctamente"}

# 6. Registrar el router en la aplicación FastAPI
app.include_router(router)