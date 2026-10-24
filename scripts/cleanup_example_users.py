import argparse
import sys
from pathlib import Path

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import database, models


def limpiar_usuarios_example(db: Session, *, aplicar: bool = False) -> tuple[int, int]:
    filtro_usuario = func.lower(models.User.email).like("%@example.com")
    usuarios = db.query(models.User).filter(filtro_usuario).all()
    user_ids = [usuario.id for usuario in usuarios]
    filtro_voluntario = func.lower(models.Voluntario.email).like("%@example.com")
    if user_ids:
        filtro_voluntario = or_(
            filtro_voluntario,
            models.Voluntario.user_id.in_(user_ids),
        )
    voluntarios = db.query(models.Voluntario).filter(filtro_voluntario).all()

    if aplicar:
        for voluntario in voluntarios:
            db.query(models.Jornada).filter(
                models.Jornada.Pasillero_id == voluntario.id,
            ).update(
                {models.Jornada.Pasillero_id: None},
                synchronize_session=False,
            )
            db.delete(voluntario)
        for usuario in usuarios:
            db.delete(usuario)
        db.commit()
    else:
        db.rollback()

    return len(usuarios), len(voluntarios)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Elimina usuarios y perfiles voluntarios @example.com."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Aplica los cambios. Sin esta opción solo muestra el conteo.",
    )
    args = parser.parse_args()

    db = database.SessionLocal()
    try:
        usuarios, voluntarios = limpiar_usuarios_example(db, aplicar=args.apply)
        accion = "Eliminados" if args.apply else "Encontrados (sin eliminar)"
        print(
            f"{accion}: {usuarios} usuarios y {voluntarios} perfiles voluntarios "
            "con correo @example.com."
        )
        if not args.apply:
            print("Ejecuta con --apply para aplicar la limpieza.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
