workspace "Proyecto Universitario - Sistema API REST" "Modelo C4 completo de la arquitectura del sistema" {

    model {
        # -------------------------------------------------------------
        # ACTORES / USUARIOS
        # -------------------------------------------------------------
        usuario = person "Coordinador / Usuario" "Usuario encargado de interactuar con el sistema (gestión de voluntarios, guardias y reportes)." "Usuario"
        admin = person "Administrador del Sistema" "Administrador encargado del mantenimiento y gestión global de accesos." "Admin"

        # -------------------------------------------------------------
        # NIVEL 1: SISTEMA EN CONTEXTO (System Context)
        # -------------------------------------------------------------
        sistema = softwareSystem "Sistema de Gestión API REST" "Plataforma centralizada para la automatización de procesamiento de voluntarios, guardias y reportes post-visita." {

            # -------------------------------------------------------------
            # NIVEL 2: CONTENEDORES (Containers)
            # -------------------------------------------------------------
            webApp = container "Cliente Web / SPA" "Interfaz de usuario responsiva para la gestión de datos." "HTML, CSS, JavaScript (MVC / Frontend)" "Web Browser"
            
            apiRest = container "API REST Service" "Procesa las peticiones, ejecuta la lógica de negocio y aplica seguridad JWT." "Python + FastAPI" "API" {
                
                # -------------------------------------------------------------
                # NIVEL 3: COMPONENTES (Components)
                # -------------------------------------------------------------
                authController = component "Auth Controller / Middleware" "Gestiona la autenticación de usuarios, protección de rutas y generación de tokens JWT." "FastAPI Depends / OAuth2"
                voluntariosComponent = component "Módulo de Voluntarios" "Administra el registro, edición y consulta de datos de voluntarios." "Python Package / Domain Logic"
                guardiasComponent = component "Módulo de Guardias" "Gestiona la programación, asignación y seguimiento de guardias." "Python Package / Domain Logic"
                reportesComponent = component "Módulo de Reportes Post-Visita" "Genera e interpreta los datos post-visita e informes descargables." "Python Package / Domain Logic"
                dbRepository = component "Database Repository / ORM" "Gestiona el acceso a datos y las transacciones en la base de datos." "SQLAlchemy / ORM"

                # -------------------------------------------------------------
                # NIVEL 4: CÓDIGO / CLASES (Code / Classes)
                # -------------------------------------------------------------
                voluntarioControllerClass = component "VoluntarioRouter (Clase/Router)" "Endpoints de la API para /voluntarios" "FastAPI APIRouter" "Code"
                voluntarioServiceClass = component "VoluntarioService (Clase)" "Lógica de negocio y reglas de dominio para Voluntarios" "Python Class" "Code"
                voluntarioModelClass = component "VoluntarioModel (Clase/ORM)" "Mapeo de la entidad Voluntario a la base de datos" "SQLAlchemy Model Class" "Code"
                voluntarioSchemaClass = component "VoluntarioSchema (Clase/DTO)" "Validación de entrada/salida de datos" "Pydantic BaseModel" "Code"
            }

            database = container "Base de Datos Relacional" "Almacena datos normalizados de usuarios, voluntarios, guardias y reportes." "PostgreSQL" "Database"
        }

        # -------------------------------------------------------------
        # RELACIONES
        # -------------------------------------------------------------
        # Relaciones Nivel 1 (Contexto)
        usuario -> sistema "Consulta y registra guardias, reportes y voluntarios mediante la interfaz"
        admin -> sistema "Administra usuarios, asignación de roles y configuraciones del sistema"

        # Relaciones Nivel 2 (Contenedores)
        usuario -> webApp "Usa" "HTTPS"
        admin -> webApp "Usa" "HTTPS"
        webApp -> apiRest "Consume endpoints y envía credenciales" "JSON / HTTPS (API REST + JWT)"
        apiRest -> database "Lee y escribe datos en 3FN" "SQL / TCP 5432"

        # Relaciones Nivel 3 (Componentes dentro de API REST)
        webApp -> authController "Autentica y obtiene JWT" "HTTP POST /login"
        webApp -> voluntariosComponent "Envía peticiones CRUD de voluntarios" "HTTP REST /voluntarios"
        webApp -> guardiasComponent "Envía peticiones CRUD de guardias" "HTTP REST /guardias"
        webApp -> reportesComponent "Solicita reportes post-visita" "HTTP REST /reportes"

        voluntariosComponent -> authController "Valida Token JWT" "Internal Call"
        guardiasComponent -> authController "Valida Token JWT" "Internal Call"
        reportesComponent -> authController "Valida Token JWT" "Internal Call"

        voluntariosComponent -> dbRepository "Usa para persistencia" "Internal Call"
        guardiasComponent -> dbRepository "Usa para persistencia" "Internal Call"
        reportesComponent -> dbRepository "Usa para persistencia" "Internal Call"
        dbRepository -> database "Ejecuta consultas relacionales" "SQLAlchemy / PostgreSQL"

        # Relaciones Nivel 4 (Clases/Código)
        voluntarioControllerClass -> voluntarioSchemaClass "Valida petición con"
        voluntarioControllerClass -> voluntarioServiceClass "Llama métodos de"
        voluntarioServiceClass -> voluntarioModelClass "Instancia y opera con"
        voluntarioModelClass -> database "Persiste datos en tabla 'voluntarios'"
    }

    views {
        # Vista Nivel 1: Contexto
        systemContext sistema "SystemContext" {
            include *
            autoLayout lr
        }

        # Vista Nivel 2: Contenedores
        container sistema "Containers" {
            include *
            autoLayout lr
        }

        # Vista Nivel 3: Componentes
        component apiRest "Components" {
            include *
            autoLayout tb
        }

        # Vista Nivel 4: Código / Clases
        component apiRest "CodeClasses" {
            include voluntarioControllerClass voluntarioServiceClass voluntarioModelClass voluntarioSchemaClass database
            autoLayout tb
        }

        # Estilos visuales de los diagramas
        styles {
            element "Person" {
                shape Person
                background #08427b
                color #ffffff
            }
            element "Usuario" {
                background #1168bd
                color #ffffff
            }
            element "Admin" {
                background #0b4884
                color #ffffff
            }
            element "Software System" {
                background #1168bd
                color #ffffff
            }
            element "Container" {
                background #438dd5
                color #ffffff
            }
            element "Web Browser" {
                shape WebBrowser
            }
            element "Database" {
                shape Cylinder
                background #2a5a84
                color #ffffff
            }
            element "Component" {
                background #85bbf0
                color #000000
            }
            element "Code" {
                background #d4e6f1
                color #000000
                shape Component
            }
        }
    }
}