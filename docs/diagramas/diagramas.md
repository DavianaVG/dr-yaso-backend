## 1. Nivel de Contexto del Sistema (System Context)
```mermaid
C4Context
    title Diagrama de Contexto - Sistema de Gestión API REST
    
    Person(usuario, "Coordinador / Usuario", "Gestiona voluntarios, guardias y reportes.")
    Person(admin, "Administrador", "Mantenimiento y gestión global de accesos.")
    
    System(sistema, "Sistema de Gestión API REST", "Plataforma centralizada para procesamiento de voluntarios, guardias y reportes.")

    Rel(usuario, sistema, "Consulta y registra guardias, reportes y voluntarios")
    Rel(admin, sistema, "Administra usuarios, roles y configuraciones")
    ```
## 2. Nivel de Contenedores (Containers)
```mermaid
C4Container
    title Diagrama de Contenedores - Sistema API REST
    
    Person(usuario, "Coordinador / Usuario", "Usa la interfaz web")
    Person(admin, "Administrador", "Administra el sistema")

    Container_Ext(webApp, "Cliente Web / SPA", "HTML, CSS, JavaScript", "Interfaz de usuario responsiva")
    Container_Ext(apiRest, "API REST Service", "Python + FastAPI", "Procesa lógica de negocio y seguridad JWT")
    ContainerDb(database, "Base de Datos", "PostgreSQL", "Almacena datos normalizados")

    Rel(usuario, webApp, "Usa", "HTTPS")
    Rel(admin, webApp, "Usa", "HTTPS")
    Rel(webApp, apiRest, "Consume endpoints", "JSON / HTTPS + JWT")
    Rel(apiRest, database, "Lee y escribe datos", "SQL / TCP")
    ```
## 3. Nivel de Componentes (Componentes - API REST)
```mermaid
C4Component
    title Diagrama de Componentes - API REST Service
    
    Container(webApp, "Cliente Web / SPA", "Frontend", "Envía peticiones HTTP")
    
    Container_Boundary(apiRest, "API REST Service") {
        Component(authController, "Auth Controller", "FastAPI Depends", "Gestiona autenticación y JWT")
        Component(voluntariosComp, "Módulo de Voluntarios", "Python Package", "CRUD de voluntarios")
        Component(guardiasComp, "Módulo de Guardias", "Python Package", "Gestión de guardias")
        Component(reportesComp, "Módulo de Reportes", "Python Package", "Reportes post-visita")
        Component(dbRepo, "Database Repository", "SQLAlchemy ORM", "Gestión de transacciones")
    }

    ContainerDb(database, "Base de Datos", "PostgreSQL", "Persistencia")

    Rel(webApp, authController, "Autentica", "POST /login")
    Rel(webApp, voluntariosComp, "CRUD Voluntarios", "REST")
    Rel(webApp, guardiasComp, "CRUD Guardias", "REST")
    Rel(webApp, reportesComp, "Solicita reportes", "REST")
    
    Rel(voluntariosComp, authController, "Valida token")
    Rel(guardiasComp, authController, "Valida token")
    Rel(reportesComp, authController, "Valida token")
    
    Rel(voluntariosComp, dbRepo, "Persiste")
    Rel(guardiasComp, dbRepo, "Persiste")
    Rel(reportesComp, dbRepo, "Persiste")
    Rel(dbRepo, database, "SQL")
    ```
## 4. Nivel de Código / Clases (Code - Módulo Voluntarios)
```mermaid
flowchart TD
    subgraph Clases [Nivel 4: Componentes de Código y Clases]
        Router["VoluntarioRouter <br/><i>FastAPI APIRouter</i>"] -->|Valida petición con| Schema["VoluntarioSchema <br/><i>Pydantic BaseModel</i>"]
        Router -->|Llama métodos de| Service["VoluntarioService <br/><i>Python Class</i>"]
        Service -->|Instancia y opera con| Model["VoluntarioModel <br/><i>SQLAlchemy Model</i>"]
    end
    
    Model -->|Persiste datos en tabla 'voluntarios'| DB[(Base de Datos <br/><i>PostgreSQL</i>)]

    classDef codeStyle fill:#d4e6f1,stroke:#333,stroke-width:1px,color:#000;
    classDef dbStyle fill:#2a5a84,stroke:#333,stroke-width:1px,color:#fff;
    class Router,Schema,Service,Model codeStyle;
    class DB dbStyle;
    ```