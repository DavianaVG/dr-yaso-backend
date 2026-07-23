from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app import models
from app import schemas
from app.database import engine, SessionLocal

# Crear las tablas automáticamente en PostgreSQL si no existen
models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="API Asociación Civil Dr. Yaso - Sede Los Teques",
    description="Backend para la gestión de voluntarios, pasilleros y visitas.",
    version="1.0.0"
)

# Inyección de dependencia para obtener la sesión de la Base de Datos
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ---------------------------------------------------------
# ENDPOINTS CRUD: VOLUNTARIOS
# ---------------------------------------------------------

# 1. CREAR (POST)
@app.post("/voluntarios/", response_model=schemas.VoluntarioResponse, status_code=status.HTTP_211_CREATED if False else status.HTTP_201_CREATED)
def crear_voluntario(voluntario: schemas.VoluntarioCreate, db: Session = Depends(get_db)):
    # Verificar si la cédula ya existe
    db_voluntario = db.query(models.Voluntario).filter(models.Voluntario.cedula == voluntario.cedula).first()
    if db_voluntario:
        raise HTTPException(status_code=400, detail="La cédula ya se encuentra registrada")
    
    nuevo_voluntario = models.Voluntario(**voluntario.model_dump())
    db.add(nuevo_voluntario)
    db.commit()
    db.refresh(nuevo_voluntario)
    return nuevo_voluntario

# 2. LEER TODOS (GET)
@app.get("/voluntarios/", response_model=list[schemas.VoluntarioResponse])
def obtener_voluntarios(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return db.query(models.Voluntario).offset(skip).limit(limit).all()

# 3. LEER POR ID (GET)
@app.get("/voluntarios/{voluntario_id}", response_model=schemas.VoluntarioResponse)
def obtener_voluntario(voluntario_id: int, db: Session = Depends(get_db)):
    voluntario = db.query(models.Voluntario).filter(models.Voluntario.id == voluntario_id).first()
    if not voluntario:
        raise HTTPException(status_code=404, detail="Voluntario no encontrado")
    return voluntario

# 4. ACTUALIZAR (PUT)
@app.put("/voluntarios/{voluntario_id}", response_model=schemas.VoluntarioResponse)
def actualizar_voluntario(voluntario_id: int, datos: schemas.VoluntarioCreate, db: Session = Depends(get_db)):
    voluntario_db = db.query(models.Voluntario).filter(models.Voluntario.id == voluntario_id).first()
    if not voluntario_db:
        raise HTTPException(status_code=404, detail="Voluntario no encontrado")
    
    for key, value in datos.model_dump().items():
        setattr(voluntario_db, key, value)
        
    db.commit()
    db.refresh(voluntario_db)
    return voluntario_db

# 5. ELIMINAR (DELETE)
@app.delete("/voluntarios/{voluntario_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_voluntario(voluntario_id: int, db: Session = Depends(get_db)):
    voluntario_db = db.query(models.Voluntario).filter(models.Voluntario.id == voluntario_id).first()
    if not voluntario_db:
        raise HTTPException(status_code=404, detail="Voluntario no encontrado")
    
    db.delete(voluntario_db)
    db.commit()
    return None