from app.database import SessionLocal
from app import models
from app.models import UserRole
from app.security import get_password_hash

db = SessionLocal()

email_usuario = "davinagonza2026@gmail.com"
nueva_clave = "Daviana4*"

user = db.query(models.User).filter(models.User.email == email_usuario).first()

if user:
    user.hashed_password = get_password_hash(nueva_clave)
    # Actualizamos el rol por si acaso no era coordinador general
    user.role = UserRole.COORDINADOR_GENERAL
    db.commit()
    print(f"✅ Contraseña y rol actualizados con éxito para: {email_usuario}")
else:
    # Creamos el usuario con el rol y los campos exactos del modelo
    nuevo_usuario = models.User(
        email=email_usuario,
        hashed_password=get_password_hash(nueva_clave),
        nombre="Daviana",
        role=UserRole.COORDINADOR_GENERAL,  # Usamos 'role' tal como está en models.py
        is_active=True
    )
    db.add(nuevo_usuario)
    db.commit()
    print(f"🎉 Usuario creado con éxito: {email_usuario} (Coordinador General)")

db.close()