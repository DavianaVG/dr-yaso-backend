from app.database import engine, Base
# Importamos explícitamente las clases para que SQLAlchemy las registre obligatoriamente
from app.models import Voluntario, Visita, voluntario_visita 

def inicializar_base_de_datos():
    print("=============================================")
    print("Iniciando creación de tablas en PostgreSQL...")
    print("=============================================")
    
    # Esta línea crea físicamente las tablas en la base de datos dr_yaso
    Base.metadata.create_all(bind=engine)
    
    print("¡Tablas creadas exitosamente en 'dr_yaso'!")
    print("=============================================")

if __name__ == "__main__":
    inicializar_base_de_datos()