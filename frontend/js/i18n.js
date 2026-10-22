const I18N_MESSAGES = {
    es: {
        "language.toEnglish": "English",
        "language.toSpanish": "Español",
        "brand.logoAlt": "Logo de Doctor Yaso Internacional",
        "nav.home": "Inicio",
        "nav.volunteers": "Voluntarios",
        "nav.visits": "Visitas",
        "nav.openMenu": "Abrir menú",
        "dashboard.pageTitle": "Dr. Yaso - Inicio",
        "dashboard.coordinator": "Coordinador",
        "dashboard.volunteer": "Voluntario",
        "login.title": "Iniciar sesión",
        "login.coordinator": "Coordinador",
        "login.volunteer": "Voluntario",
        "login.email": "Correo electrónico",
        "login.password": "Contraseña",
        "login.enter": "Entrar",
        "login.recover": "Recuperar contraseña",
        "login.recoverTitle": "Recuperar contraseña",
        "login.sendRequest": "Enviar solicitud",
        "login.invalidCredentials": "Credenciales incorrectas.",
        "login.genericError": "Error al iniciar sesión: {message}",
        "login.volunteerRoleMismatch": "Esta cuenta tiene acceso de voluntario. Para solicitar permisos de Coordinador General, contacta al Coordinador General de tu sede.",
        "login.coordinatorRoleMismatch": "Esta cuenta tiene acceso de Coordinador General. Selecciona el acceso de Coordinador para continuar.",
        "login.recoveryError": "No se pudo procesar la solicitud.",
        "login.recoverySuccess": "Solicitud procesada.",
        "login.recoveryErrorWithMessage": "Error al procesar la solicitud: {message}",
        "reset.pageTitle": "Restablecer contraseña - Doctor Yaso",
        "reset.title": "Restablecer contraseña",
        "reset.description": "Elige una contraseña nueva para tu cuenta.",
        "reset.newPassword": "Nueva contraseña",
        "reset.confirmPassword": "Confirmar contraseña",
        "reset.save": "Guardar contraseña",
        "reset.updatedTitle": "¡Contraseña actualizada!",
        "reset.updatedDescription": "Tu contraseña ha sido guardada correctamente.",
        "reset.accept": "Aceptar",
        "reset.successStatus": "Tu contraseña ha sido guardada correctamente. Pulsa Aceptar para iniciar sesión.",
        "reset.invalidLinkTitle": "Enlace no válido",
        "reset.invalidLinkMessage": "El enlace no contiene un token de recuperación.",
        "reset.passwordMismatchTitle": "Las contraseñas no coinciden",
        "reset.passwordMismatchMessage": "Verifica ambos campos e inténtalo de nuevo.",
        "reset.passwordInvalidTitle": "Contraseña no válida",
        "reset.passwordInvalidMessage": "Debe tener al menos 8 caracteres, incluir un número y un carácter especial.",
        "reset.failedTitle": "No se pudo actualizar",
        "reset.failedMessage": "Ocurrió un error al intentar cambiar la contraseña.",
        "reset.connectionTitle": "Error de conexión",
        "reset.connectionMessage": "No se pudo conectar con el servidor. Inténtalo de nuevo más tarde.",
        "volunteers.pageTitle": "Dr. Yaso - Gestión de voluntarios",
        "volunteers.title": "Voluntarios",
        "volunteers.subtitle": "Directorio operativo de la sede",
        "volunteers.refresh": "Actualizar listado",
        "volunteers.register": "Registrar",
        "volunteers.registeredTitle": "Voluntario registrado",
        "volunteers.credentialsDescription": "Entrega estas credenciales temporales al voluntario:",
        "volunteers.email": "Correo:",
        "volunteers.temporaryPassword": "Contraseña temporal:",
        "volunteers.updated": "Los datos del voluntario se actualizaron correctamente.",
        "institutions.title": "Catálogo de instituciones",
        "institutions.name": "Nombre del lugar",
        "institutions.columnName": "Institución",
        "institutions.address": "Dirección",
        "institutions.optional": "(opcional)",
        "institutions.add": "Agregar",
        "institutions.loading": "Cargando instituciones...",
        "institutions.empty": "Todavía no hay instituciones registradas.",
        "institutions.noAddress": "Sin dirección",
        "institutions.deleteTitle": "Eliminar institución",
        "institutions.deleteLabel": "Eliminar {name}",
        "institutions.deleteConfirm": "¿Seguro que deseas eliminar la institución {name}?",
        "institutions.deleteError": "No se pudo eliminar la institución.",
        "institutions.loadError": "No se pudieron cargar las instituciones.",
        "institutions.createError": "No se pudo registrar la institución.",
        "institutions.duplicate": "Ya existe una institución con ese nombre.",
        "institutions.inUse": "No se puede eliminar una institución asociada a jornadas.",
        "institutions.notFound": "Institución no encontrada.",
        "institutions.inactive": "La institución no existe o está inactiva.",
        "volunteers.listTitle": "Listado de voluntarios",
        "volunteers.searchPlaceholder": "Buscar voluntario",
        "volunteers.searchLabel": "Buscar por cédula, nombre, teléfono o correo",
        "volunteers.id": "Cédula",
        "volunteers.fullName": "Nombre completo",
        "volunteers.stageName": "Nombre clown",
        "volunteers.phone": "Teléfono",
        "volunteers.status": "Estatus operativo",
        "volunteers.actions": "Acciones",
        "volunteers.loading": "Cargando voluntarios...",
        "volunteers.empty": "Todavía no hay voluntarios registrados.",
        "volunteers.noSearchResults": "No se encontraron voluntarios con esa búsqueda.",
        "volunteers.count": "{count} voluntarios",
        "volunteers.countOne": "1 voluntario",
        "volunteers.countFiltered": "{shown} de {total} voluntarios",
        "volunteers.unassigned": "Sin asignar",
        "volunteers.active": "Activo",
        "volunteers.inactive": "Inactivo",
        "volunteers.editTitle": "Editar datos del voluntario",
        "volunteers.editLabel": "Editar a {name}",
        "volunteers.deleteTitle": "Eliminar voluntario y datos asociados",
        "volunteers.deleteLabel": "Eliminar a {name}",
        "volunteers.deleteConfirm": "¿Seguro que deseas eliminar a {name} y todos sus datos asociados, incluidas asistencias y cuenta de acceso? Esta acción no se puede deshacer.",
        "volunteers.deleteSuccess": "Se eliminaron el voluntario y sus datos asociados.",
        "volunteers.deleteError": "No se pudo eliminar el voluntario.",
        "volunteers.loadError": "No se pudo conectar con el servidor.",
        "volunteers.sessionExpired": "La sesión expiró. Inicia sesión nuevamente.",
        "volunteers.forbidden": "No tienes permisos para gestionar voluntarios.",
        "volunteers.cgRequired": "Inicia sesión como Coordinador General para gestionar voluntarios.",
        "volunteers.duplicate": "Ya existe otro voluntario con esa cédula, correo o teléfono.",
        "volunteers.accountDuplicate": "Ya existe un usuario con ese correo electrónico.",
        "volunteers.idValidation": "La cédula debe tener el formato V-12345678.",
        "volunteers.nameValidation": "El nombre y el apellido solo pueden contener letras, espacios, guiones o apóstrofes.",
        "volunteers.phoneValidation": "El teléfono debe tener el formato +584241465052 o 04241465052.",
        "volunteers.emailValidation": "Introduce una dirección de correo válida.",
        "volunteers.notFound": "Voluntario no encontrado.",
        "volunteers.createError": "No se pudo registrar el voluntario.",
        "volunteers.registerTitle": "Registrar voluntario",
        "volunteers.editFormTitle": "Editar voluntario",
        "volunteers.idLabel": "Cédula",
        "volunteers.idPlaceholder": "V-12345678",
        "volunteers.idTitle": "Usa el formato V-12345678.",
        "volunteers.firstName": "Nombre",
        "volunteers.lastName": "Apellido",
        "volunteers.stageNameOptional": "Nombre clown (opcional)",
        "volunteers.stageNamePlaceholder": "Ej: Dr. Sonrisa",
        "volunteers.phoneLabel": "Teléfono",
        "volunteers.phonePlaceholder": "04241465052",
        "volunteers.emailLabel": "Correo electrónico",
        "volunteers.activeCheckbox": "Voluntario activo",
        "common.close": "Cerrar",
        "common.cancel": "Cancelar",
        "common.save": "Registrar",
        "common.update": "Actualizar",
        "common.adding": "Registrando...",
        "common.updating": "Actualizando...",
        "common.retry": "Reintentar",
        "common.errorHttp": "No se pudo completar la solicitud (HTTP {status}).",
        "common.emptyResponse": "La API respondió sin contenido.",
        "common.unknownError": "Ocurrió un error inesperado.",
        "common.nameRequired": "El nombre del lugar es obligatorio.",
        "visits.pageTitle": "Visitas - Doctor Yaso"
    },
    en: {
        "language.toEnglish": "English",
        "language.toSpanish": "Español",
        "brand.logoAlt": "Doctor Yaso International logo",
        "nav.home": "Home",
        "nav.volunteers": "Volunteers",
        "nav.visits": "Visits",
        "nav.openMenu": "Open menu",
        "dashboard.pageTitle": "Dr. Yaso - Home",
        "dashboard.coordinator": "Coordinator",
        "dashboard.volunteer": "Volunteer",
        "login.title": "Sign in",
        "login.coordinator": "Coordinator",
        "login.volunteer": "Volunteer",
        "login.email": "Email address",
        "login.password": "Password",
        "login.enter": "Sign in",
        "login.recover": "Reset password",
        "login.recoverTitle": "Reset password",
        "login.sendRequest": "Send request",
        "login.invalidCredentials": "Incorrect email or password.",
        "login.genericError": "Sign-in error: {message}",
        "login.volunteerRoleMismatch": "This account has volunteer access. Contact your branch's General Coordinator to request General Coordinator permissions.",
        "login.coordinatorRoleMismatch": "This account has General Coordinator access. Select Coordinator sign-in to continue.",
        "login.recoveryError": "The request could not be processed.",
        "login.recoverySuccess": "Request processed.",
        "login.recoveryErrorWithMessage": "Request error: {message}",
        "reset.pageTitle": "Reset password - Doctor Yaso",
        "reset.title": "Reset password",
        "reset.description": "Choose a new password for your account.",
        "reset.newPassword": "New password",
        "reset.confirmPassword": "Confirm password",
        "reset.save": "Save password",
        "reset.updatedTitle": "Password updated!",
        "reset.updatedDescription": "Your password has been saved successfully.",
        "reset.accept": "Continue",
        "reset.successStatus": "Your password has been saved. Select Continue to sign in.",
        "reset.invalidLinkTitle": "Invalid link",
        "reset.invalidLinkMessage": "The link does not contain a password reset token.",
        "reset.passwordMismatchTitle": "Passwords do not match",
        "reset.passwordMismatchMessage": "Check both fields and try again.",
        "reset.passwordInvalidTitle": "Invalid password",
        "reset.passwordInvalidMessage": "Use at least 8 characters, including a number and a special character.",
        "reset.failedTitle": "Could not update password",
        "reset.failedMessage": "An error occurred while changing the password.",
        "reset.connectionTitle": "Connection error",
        "reset.connectionMessage": "Could not connect to the server. Please try again later.",
        "volunteers.pageTitle": "Dr. Yaso - Volunteer Management",
        "volunteers.title": "Volunteers",
        "volunteers.subtitle": "Branch operations directory",
        "volunteers.refresh": "Refresh list",
        "volunteers.register": "Register",
        "volunteers.registeredTitle": "Volunteer registered",
        "volunteers.credentialsDescription": "Give these temporary credentials to the volunteer:",
        "volunteers.email": "Email:",
        "volunteers.temporaryPassword": "Temporary password:",
        "volunteers.updated": "Volunteer details updated successfully.",
        "institutions.title": "Institution catalog",
        "institutions.name": "Place name",
        "institutions.columnName": "Institution",
        "institutions.address": "Address",
        "institutions.optional": "(optional)",
        "institutions.add": "Add",
        "institutions.loading": "Loading institutions...",
        "institutions.empty": "No institutions have been registered yet.",
        "institutions.noAddress": "No address",
        "institutions.deleteTitle": "Delete institution",
        "institutions.deleteLabel": "Delete {name}",
        "institutions.deleteConfirm": "Are you sure you want to delete {name}?",
        "institutions.deleteError": "Could not delete the institution.",
        "institutions.loadError": "Could not load institutions.",
        "institutions.createError": "Could not register the institution.",
        "institutions.duplicate": "An institution with that name already exists.",
        "institutions.inUse": "An institution linked to visits cannot be deleted.",
        "institutions.notFound": "Institution not found.",
        "institutions.inactive": "The institution does not exist or is inactive.",
        "volunteers.listTitle": "Volunteer directory",
        "volunteers.searchPlaceholder": "Search volunteers",
        "volunteers.searchLabel": "Search by ID, name, phone, or email",
        "volunteers.id": "ID number",
        "volunteers.fullName": "Full name",
        "volunteers.stageName": "Clown name",
        "volunteers.phone": "Phone",
        "volunteers.status": "Operational status",
        "volunteers.actions": "Actions",
        "volunteers.loading": "Loading volunteers...",
        "volunteers.empty": "No volunteers have been registered yet.",
        "volunteers.noSearchResults": "No volunteers match that search.",
        "volunteers.count": "{count} volunteers",
        "volunteers.countOne": "1 volunteer",
        "volunteers.countFiltered": "{shown} of {total} volunteers",
        "volunteers.unassigned": "Unassigned",
        "volunteers.active": "Active",
        "volunteers.inactive": "Inactive",
        "volunteers.editTitle": "Edit volunteer details",
        "volunteers.editLabel": "Edit {name}",
        "volunteers.deleteTitle": "Delete volunteer and related data",
        "volunteers.deleteLabel": "Delete {name}",
        "volunteers.deleteConfirm": "Delete {name} and all associated data, including attendance records and the login account? This cannot be undone.",
        "volunteers.deleteSuccess": "Volunteer and associated data deleted.",
        "volunteers.deleteError": "Could not delete the volunteer.",
        "volunteers.loadError": "Could not connect to the server.",
        "volunteers.sessionExpired": "Your session expired. Please sign in again.",
        "volunteers.forbidden": "You do not have permission to manage volunteers.",
        "volunteers.cgRequired": "Sign in as a General Coordinator to manage volunteers.",
        "volunteers.duplicate": "Another volunteer already uses that ID number, email, or phone number.",
        "volunteers.accountDuplicate": "A user account already uses that email address.",
        "volunteers.idValidation": "The ID number must use the format V-12345678.",
        "volunteers.nameValidation": "First and last names may contain letters, spaces, hyphens, or apostrophes only.",
        "volunteers.phoneValidation": "Use the format +584241465052 or 04241465052 for the phone number.",
        "volunteers.emailValidation": "Enter a valid email address.",
        "volunteers.notFound": "Volunteer not found.",
        "volunteers.createError": "Could not register the volunteer.",
        "volunteers.registerTitle": "Register volunteer",
        "volunteers.editFormTitle": "Edit volunteer",
        "volunteers.idLabel": "ID number",
        "volunteers.idPlaceholder": "V-12345678",
        "volunteers.idTitle": "Use the format V-12345678.",
        "volunteers.firstName": "First name",
        "volunteers.lastName": "Last name",
        "volunteers.stageNameOptional": "Clown name (optional)",
        "volunteers.stageNamePlaceholder": "e.g. Dr. Smile",
        "volunteers.phoneLabel": "Phone",
        "volunteers.phonePlaceholder": "04141465052",
        "volunteers.emailLabel": "Email address",
        "volunteers.activeCheckbox": "Active volunteer",
        "common.close": "Close",
        "common.cancel": "Cancel",
        "common.save": "Register",
        "common.update": "Update",
        "common.adding": "Registering...",
        "common.updating": "Updating...",
        "common.retry": "Retry",
        "common.errorHttp": "The request could not be completed (HTTP {status}).",
        "common.emptyResponse": "The API returned no content.",
        "common.unknownError": "An unexpected error occurred.",
        "common.nameRequired": "Place name is required.",
        "visits.pageTitle": "Visits - Doctor Yaso",
        "visits.title": "Jornadas / Visitas",
        "visits.subtitle": "Histórico operativo y generación de reportes"
    }
};

const I18n = (() => {
    const storageKey = "dr-yaso-language";
    let language = localStorage.getItem(storageKey) === "en" ? "en" : "es";

    function t(key, values = {}) {
        const template = I18N_MESSAGES[language][key] ?? I18N_MESSAGES.es[key] ?? key;
        return template.replace(/\{(\w+)\}/g, (match, name) => values[name] ?? match);
    }

    function apply(root = document) {
        document.documentElement.lang = language;
        if (root instanceof Element && root.matches("[data-i18n]")) {
            root.textContent = t(root.dataset.i18n);
        }

        root.querySelectorAll?.("[data-i18n]").forEach((element) => {
            element.textContent = t(element.dataset.i18n);
        });
        root.querySelectorAll?.("[data-i18n-placeholder]").forEach((element) => {
            element.placeholder = t(element.dataset.i18nPlaceholder);
        });
        root.querySelectorAll?.("[data-i18n-title]").forEach((element) => {
            element.title = t(element.dataset.i18nTitle);
        });
        root.querySelectorAll?.("[data-i18n-alt]").forEach((element) => {
            element.alt = t(element.dataset.i18nAlt);
        });
        root.querySelectorAll?.("[data-i18n-aria-label]").forEach((element) => {
            element.setAttribute("aria-label", t(element.dataset.i18nAriaLabel));
        });

        const pageTitle = document.querySelector("title[data-i18n]");
        if (pageTitle) pageTitle.textContent = t(pageTitle.dataset.i18n);

        const toggle = document.getElementById("language-toggle");
        if (toggle) {
            const targetLanguageKey = language === "es" ? "language.toEnglish" : "language.toSpanish";
            toggle.textContent = t(targetLanguageKey);
            toggle.setAttribute("aria-label", t(targetLanguageKey));
        }
    }

    function setLanguage(nextLanguage) {
        if (!I18N_MESSAGES[nextLanguage]) return;
        language = nextLanguage;
        localStorage.setItem(storageKey, language);
        apply();
        document.dispatchEvent(new CustomEvent("dr-yaso-language-change", { detail: { language } }));
    }

    function toggleLanguage() {
        setLanguage(language === "es" ? "en" : "es");
    }

    document.addEventListener("DOMContentLoaded", () => {
        document.getElementById("language-toggle")?.addEventListener("click", toggleLanguage);
        apply();
    });

    return { t, apply, setLanguage, getLanguage: () => language };
})();

window.I18n = I18n;
window.t = I18n.t;
