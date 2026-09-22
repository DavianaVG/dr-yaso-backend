from app import database, models, schemas


DATOS_LIMPIOS = [
    {
        'cedula': 'V-27600426',
        'nombre': 'Joikert',
        'apellido': 'Rodriguez',
        'stage_name': 'Acuarelo',
        'email': 'chinojoikert@gmail.com',
        'telefono': '+584242647565',
        'activo': True,
    },
    {
        'cedula': 'V-30222914',
        'nombre': 'Juan',
        'apellido': 'Carmona',
        'stage_name': 'Amor',
        'email': 'ejemplo@gmail.com',
        'telefono': '+584122222222',
        'activo': True,
    },
    {
        'cedula': 'V-12345678',
        'nombre': 'Ana',
        'apellido': 'Pérez',
        'stage_name': 'Alegria',
        'email': 'ana@gmail.com',
        'telefono': '+584120000001',
        'activo': True,
    },
    {
        'cedula': 'V-87654321',
        'nombre': 'Carlos',
        'apellido': 'Gómez',
        'stage_name': 'Sushi',
        'email': 'carlos@gmail.com',
        'telefono': '+584120000002',
        'activo': True,
    },
]


models.Base.metadata.create_all(bind=database.engine)
db = database.SessionLocal()
try:
    db.query(models.Voluntario).delete()
    voluntarios = [
        models.Voluntario(**schemas.VoluntarioCreate(**datos).model_dump())
        for datos in DATOS_LIMPIOS
    ]
    db.add_all(voluntarios)
    db.commit()
    print(f'{len(voluntarios)} voluntarios cargados correctamente en app.db.')
except Exception:
    db.rollback()
    raise
finally:
    db.close()