from datetime import datetime

from scripts.cleanup_example_users import limpiar_usuarios_example
from app import models


def test_cleanup_deletes_example_users_and_volunteers_without_deleting_visits(db):
    user = models.User(
        email="volunteer@example.com",
        hashed_password="hashed",
        role=models.UserRole.VOLUNTARIO,
        is_active=True,
    )
    institution = models.Institucion(
        nombre_lugar="Hospital de Prueba",
        direccion="Los Teques",
        is_active=True,
    )
    db.add_all([user, institution])
    db.flush()
    volunteer = models.Voluntario(
        user_id=user.id,
        cedula="V-11112222",
        nombre="Voluntario",
        apellido="De Prueba",
        email=user.email,
        telefono="+584120000001",
        activo=True,
        estatus_operativo=models.EstatusOperativo.ACTIVO,
    )
    db.add(volunteer)
    db.flush()
    visit = models.Jornada(
        fecha_hora=datetime(2026, 10, 22, 9, 0),
        lugar_id=institution.id,
        Pasillero_id=volunteer.id,
        estado=models.EstadoJornada.PROGRAMADA,
    )
    db.add(visit)
    db.commit()

    assert limpiar_usuarios_example(db) == (1, 1)
    assert db.query(models.User).filter_by(email=user.email).one_or_none() is not None

    assert limpiar_usuarios_example(db, aplicar=True) == (1, 1)
    assert db.query(models.User).filter_by(email=user.email).one_or_none() is None
    assert db.query(models.Voluntario).filter_by(email=user.email).one_or_none() is None
    db.refresh(visit)
    assert visit.Pasillero_id is None
