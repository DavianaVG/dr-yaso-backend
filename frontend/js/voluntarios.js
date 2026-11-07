const API_URL = "/api/voluntarios";
const INSTITUCIONES_URL = "/api/instituciones/";
const COORDINADORES_URL = "/api/coordinadores/";
let voluntarioEditandoId = null;
let voluntariosCargados = [];
let institucionesCargadas = [];
let coordinadoresCargados = [];
let historialVoluntarioSeleccionado = [];
let trimestreHistorialVoluntario = Math.floor(new Date().getMonth() / 3);
let anioHistorialVoluntario = new Date().getFullYear();
let solicitudHistorialVoluntario = 0;

document.addEventListener("DOMContentLoaded", () => {
    if (
        !localStorage.getItem("token")
        || localStorage.getItem("role") !== "coordinador_general"
    ) {
        redirigirAlLogin();
        return;
    }

    document.getElementById("form-voluntario").addEventListener("submit", registrarVoluntario);
    document.getElementById("form-coordinador").addEventListener("submit", registrarCoordinador);
    document.getElementById("buscar-voluntario").addEventListener("input", renderizarVoluntarios);
    document.getElementById("historial-voluntario-anterior").addEventListener(
        "click",
        () => cambiarTrimestreHistorialVoluntario(-1),
    );
    document.getElementById("historial-voluntario-siguiente").addEventListener(
        "click",
        () => cambiarTrimestreHistorialVoluntario(1),
    );
    const selectorAnioHistorial = document.getElementById("historial-voluntario-anio");
    selectorAnioHistorial.addEventListener("change", () => {
        anioHistorialVoluntario = Number(selectorAnioHistorial.value);
        actualizarVistaTrimestreHistorialVoluntario();
    });
    llenarSelectorAnioHistorialVoluntario();
    document.addEventListener("dr-yaso-language-change", () => {
        cargarVoluntarios();
        cargarInstituciones();
        cargarCoordinadores();
        actualizarVistaTrimestreHistorialVoluntario();
        document.getElementById("error-institucion").hidden = true;
    });
    const inputCedula = document.getElementById("input-cedula");
    inputCedula.addEventListener("focus", () => {
        if (!inputCedula.value) {
            inputCedula.value = "V-";
            inputCedula.setSelectionRange(2, 2);
        }
    });
    inputCedula.addEventListener("input", () => {
        const value = inputCedula.value.toUpperCase();
        let formattedValue = value;
        if (/^\d/.test(value)) {
            formattedValue = `V-${value}`;
        } else if (/^V\d/.test(value)) {
            formattedValue = `V-${value.slice(1)}`;
        }

        if (formattedValue !== inputCedula.value) {
            const cursor = inputCedula.selectionStart;
            inputCedula.value = formattedValue;
            if (cursor !== null) {
                const addedPrefixLength = formattedValue.length - value.length;
                inputCedula.setSelectionRange(cursor + addedPrefixLength, cursor + addedPrefixLength);
            }
        }
    });
    document.getElementById("btn-recargar").addEventListener("click", () => {
        cargarVoluntarios();
        cargarInstituciones();
        cargarCoordinadores();
    });
    document.getElementById("cerrar-credenciales").addEventListener("click", () => {
        document.getElementById("resultado-registro").hidden = true;
    });
    document.getElementById("cerrar-actualizacion").addEventListener("click", () => {
        document.getElementById("resultado-actualizacion").hidden = true;
    });
    document.querySelector('[data-bs-target="#modal-voluntario"]').addEventListener("click", prepararRegistroVoluntario);
    document.getElementById("form-institucion").addEventListener("submit", registrarInstitucion);
    document.getElementById("btn-agregar-coordinador").hidden =
        localStorage.getItem("role") !== "coordinador_general";
    cargarVoluntarios();
    cargarInstituciones();
    cargarCoordinadores();
});

function obtenerHeadersAutorizacion(headers = {}) {
    const token = localStorage.getItem("token");
    const rol = localStorage.getItem("role");

    if (!token || rol !== "coordinador_general") {
        throw new Error(t("volunteers.cgRequired"));
    }

    return {
        ...headers,
        Authorization: `Bearer ${token}`,
        "ngrok-skip-browser-warning": "69420",
        "Content-Type": "application/json",
    };
}

function obtenerHeadersUsuario(headers = {}) {
    const token = localStorage.getItem("token");
    if (!token) {
        throw new Error(t("volunteers.sessionExpired"));
    }
    return {
        ...headers,
        Authorization: `Bearer ${token}`,
        "ngrok-skip-browser-warning": "69420",
        "Content-Type": "application/json",
    };
}

function obtenerEmailSesion() {
    try {
        const token = localStorage.getItem("token");
        const segmento = token.split(".")[1];
        if (!segmento) return null;
        const payload = segmento
            .replace(/-/g, "+")
            .replace(/_/g, "/")
            .padEnd(Math.ceil(segmento.length / 4) * 4, "=");
        const bytes = Uint8Array.from(atob(payload), (character) => character.charCodeAt(0));
        return JSON.parse(new TextDecoder().decode(bytes)).sub || null;
    } catch {
        return null;
    }
}

function redirigirAlLogin() {
    localStorage.removeItem("token");
    localStorage.removeItem("role");
    const loginUrl = new URL("index.html?action=login", window.location.href);
    const enLogin = window.location.pathname === loginUrl.pathname
        && new URLSearchParams(window.location.search).get("action") === "login";
    if (!enLogin) {
        window.location.replace(loginUrl.href);
    }
}

async function obtenerDetalleError(response) {
    let data = {};
    try {
        data = await response.json();
    } catch {
        // La API puede responder con un cuerpo vacío.
    }

    if (response.status === 401) {
        redirigirAlLogin();
    }

    if (Array.isArray(data.detail)) {
        return data.detail.map((error) => traducirErrorBackend(error.msg)).join(" ");
    }
    if (typeof data.detail === "string") {
        return traducirErrorBackend(data.detail);
    }
    if (response.status === 401) {
        return t("volunteers.sessionExpired");
    }
    if (response.status === 403) {
        return t("volunteers.forbidden");
    }
    return t("common.errorHttp", { status: response.status });
}

function traducirErrorBackend(mensaje) {
    const errores = [
        [/Ya existe (otro )?voluntario con esa cédula, correo o teléfono/i, "volunteers.duplicate"],
        [/Ya existe un usuario con ese correo/i, "volunteers.accountDuplicate"],
        [/El correo ya se encuentra registrado/i, "volunteers.accountDuplicate"],
        [/No puedes eliminar tu propio acceso/i, "coordinators.selfDelete"],
        [/Ya existe una institución con ese nombre/i, "institutions.duplicate"],
        [/No se puede eliminar una institución asociada a jornadas/i, "institutions.inUse"],
        [/Institución no encontrada/i, "institutions.notFound"],
        [/La institución no existe o está inactiva/i, "institutions.inactive"],
        [/Voluntario no encontrado/i, "volunteers.notFound"],
        [/La cédula debe tener el formato/i, "volunteers.idValidation"],
        [/El nombre y el apellido solo pueden contener/i, "volunteers.nameValidation"],
        [/El teléfono debe tener el formato/i, "volunteers.phoneValidation"],
        [/valid email address/i, "volunteers.emailValidation"],
    ];
    const match = errores.find(([pattern]) => pattern.test(mensaje));
    return match ? t(match[1]) : mensaje;
}

function mostrarEstadoTabla(mensaje, tipo = "muted", permitirReintento = false) {
    const tbody = document.getElementById("tabla-voluntarios");
    const fila = document.createElement("tr");
    const celda = document.createElement("td");
    celda.colSpan = 7;
    celda.className = `text-center text-${tipo} py-4`;
    celda.textContent = mensaje;

    if (permitirReintento) {
        const boton = document.createElement("button");
        boton.type = "button";
        boton.className = "btn btn-sm btn-outline-danger ms-2";
        boton.textContent = t("common.retry");
        boton.addEventListener("click", cargarVoluntarios);
        celda.append(" ", boton);
    }

    fila.appendChild(celda);
    tbody.replaceChildren(fila);
}

function agregarCelda(fila, texto, className = "") {
    const celda = document.createElement("td");
    celda.textContent = texto;
    if (className) celda.className = className;
    fila.appendChild(celda);
    return celda;
}

function normalizarTextoBusqueda(valor) {
    return String(valor ?? "")
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLocaleLowerCase();
}

function renderizarVoluntarios() {
    const query = normalizarTextoBusqueda(document.getElementById("buscar-voluntario").value.trim());
    const voluntariosFiltrados = voluntariosCargados.filter((voluntario) => {
        const campos = [
            voluntario.cedula,
            voluntario.nombre,
            voluntario.apellido,
            voluntario.stage_name,
            voluntario.telefono,
            voluntario.email,
        ];
        return campos.some((campo) => normalizarTextoBusqueda(campo).includes(query));
    });

    if (voluntariosFiltrados.length === 0) {
        mostrarEstadoTabla(query ? t("volunteers.noSearchResults") : t("volunteers.empty"));
        document.getElementById("total-voluntarios").textContent = query
            ? t("volunteers.countFiltered", { shown: 0, total: voluntariosCargados.length })
            : t("volunteers.count", { count: 0 });
        return;
    }

    const filas = voluntariosFiltrados.map((voluntario) => {
        const fila = document.createElement("tr");
        agregarCelda(fila, voluntario.cedula || "", "fw-semibold");
        const celdaNombre = document.createElement("td");
        const botonHistorial = document.createElement("button");
        const nombreCompleto = [voluntario.nombre, voluntario.apellido].filter(Boolean).join(" ");
        botonHistorial.type = "button";
        botonHistorial.className = "btn btn-link p-0 text-start fw-semibold";
        botonHistorial.textContent = nombreCompleto;
        botonHistorial.setAttribute(
            "aria-label",
            t("volunteers.historyOpen", { name: nombreCompleto }),
        );
        botonHistorial.addEventListener(
            "click",
            () => abrirHistorialVoluntario(voluntario.id),
        );
        celdaNombre.appendChild(botonHistorial);
        fila.appendChild(celdaNombre);
        const clown = voluntario.stage_name?.trim();
        agregarCelda(fila, clown && clown !== "string" ? clown : t("volunteers.unassigned"));
        agregarCelda(fila, voluntario.telefono || "");
        agregarCelda(fila, voluntario.email || "");

        const celdaEstatus = document.createElement("td");
        const badge = document.createElement("span");
        const estatus = voluntario.estatus_operativo
            || (voluntario.activo ? "Activo" : "Inactivo");
        const estados = {
            Activo: { className: "bg-success", label: "volunteers.active" },
            Pendiente: { className: "bg-warning text-dark", label: "volunteers.pending" },
            Inactivo: { className: "bg-secondary", label: "volunteers.inactive" },
        };
        const estado = estados[estatus] || estados.Inactivo;
        badge.className = `badge ${estado.className}`;
        badge.textContent = t(estado.label);
        celdaEstatus.appendChild(badge);
        fila.appendChild(celdaEstatus);

        const celdaAcciones = document.createElement("td");
        celdaAcciones.className = "text-end";
        const botonEditar = document.createElement("button");
        botonEditar.type = "button";
        botonEditar.className = "btn btn-sm btn-outline-secondary me-1";
        botonEditar.title = t("volunteers.editTitle");
        botonEditar.setAttribute("aria-label", t("volunteers.editLabel", { name: `${voluntario.nombre} ${voluntario.apellido}` }));
        botonEditar.innerHTML = '<i class="bi bi-pencil" aria-hidden="true"></i>';
        botonEditar.addEventListener("click", () => prepararEdicion(voluntario));
        celdaAcciones.appendChild(botonEditar);

        if (estatus === "Pendiente" && localStorage.getItem("role") === "coordinador_general") {
            const botonReenviar = document.createElement("button");
            botonReenviar.type = "button";
            botonReenviar.className = "btn btn-sm btn-outline-primary me-1";
            botonReenviar.title = t("volunteers.resendPasswordLink");
            botonReenviar.setAttribute(
                "aria-label",
                t("volunteers.resendPasswordLinkFor", {
                    name: `${voluntario.nombre} ${voluntario.apellido}`,
                })
            );
            botonReenviar.innerHTML = '<i class="bi bi-envelope-arrow-up" aria-hidden="true"></i>';
            botonReenviar.addEventListener(
                "click",
                () => reenviarEnlaceContrasena(voluntario.id)
            );
            celdaAcciones.appendChild(botonReenviar);
        }

        const botonEliminar = document.createElement("button");
        botonEliminar.type = "button";
        botonEliminar.className = "btn btn-sm btn-outline-danger";
        botonEliminar.title = t("volunteers.deleteTitle");
        botonEliminar.setAttribute("aria-label", t("volunteers.deleteLabel", { name: `${voluntario.nombre} ${voluntario.apellido}` }));
        botonEliminar.innerHTML = '<i class="bi bi-trash" aria-hidden="true"></i>';
        botonEliminar.addEventListener("click", () => eliminarVoluntario(voluntario.id, `${voluntario.nombre} ${voluntario.apellido}`));
        celdaAcciones.appendChild(botonEliminar);
        fila.appendChild(celdaAcciones);
        return fila;
    });

    document.getElementById("tabla-voluntarios").replaceChildren(...filas);
    document.getElementById("total-voluntarios").textContent = query
        ? t("volunteers.countFiltered", { shown: voluntariosFiltrados.length, total: voluntariosCargados.length })
        : voluntariosCargados.length === 1
            ? t("volunteers.countOne")
            : t("volunteers.count", { count: voluntariosCargados.length });
}

async function abrirHistorialVoluntario(voluntarioId) {
    const solicitud = ++solicitudHistorialVoluntario;
    historialVoluntarioSeleccionado = [];
    const ahora = new Date();
    trimestreHistorialVoluntario = Math.floor(ahora.getMonth() / 3);
    anioHistorialVoluntario = Math.max(2026, ahora.getFullYear());
    document.getElementById("historial-voluntario-anio").value =
        String(anioHistorialVoluntario);
    const estado = document.getElementById("historial-voluntario-estado");
    estado.className = "alert alert-info py-2";
    estado.textContent = t("volunteers.historyLoading");
    estado.hidden = false;
    actualizarVistaTrimestreHistorialVoluntario();
    bootstrap.Modal.getOrCreateInstance(
        document.getElementById("modal-historial-voluntario"),
    ).show();

    try {
        const response = await fetch(`${API_URL}/${voluntarioId}/estadisticas`, {
            headers: obtenerHeadersAutorizacion(),
        });
        if (!response.ok) {
            throw new Error(await obtenerDetalleError(response));
        }

        const data = await response.json();
        if (!Array.isArray(data.visitas)) {
            throw new Error(t("volunteers.historyError"));
        }
        if (solicitud !== solicitudHistorialVoluntario) return;
        historialVoluntarioSeleccionado = data.visitas;
        llenarSelectorAnioHistorialVoluntario();
        estado.hidden = true;
        actualizarVistaTrimestreHistorialVoluntario();
    } catch (error) {
        if (solicitud !== solicitudHistorialVoluntario) return;
        console.error("No se pudo cargar el historial del voluntario:", error);
        estado.className = "alert alert-danger py-2";
        estado.textContent = error.message || t("volunteers.historyError");
        estado.hidden = false;
        actualizarVistaTrimestreHistorialVoluntario();
    }
}

function cambiarTrimestreHistorialVoluntario(direccion) {
    trimestreHistorialVoluntario =
        (trimestreHistorialVoluntario + direccion + 4) % 4;
    actualizarVistaTrimestreHistorialVoluntario();
}

function llenarSelectorAnioHistorialVoluntario() {
    const selector = document.getElementById("historial-voluntario-anio");
    const anioActual = new Date().getFullYear();
    const aniosVisitas = historialVoluntarioSeleccionado
        .map((visita) => new Date(visita.fecha_hora).getFullYear())
        .filter(Number.isFinite);
    const fechasVisitas = historialVoluntarioSeleccionado
        .map((visita) => new Date(visita.fecha_hora))
        .filter((fecha) => !Number.isNaN(fecha.getTime()));
    const anios = [...new Set(aniosVisitas)].sort((a, b) => b - a);
    if (anios.length === 0) anios.push(anioActual);

    selector.replaceChildren(...anios.map(
        (anio) => new Option(String(anio), String(anio)),
    ));
    if (fechasVisitas.length) {
        const visitaMasReciente = fechasVisitas.reduce(
            (masReciente, fecha) => fecha > masReciente ? fecha : masReciente,
        );
        anioHistorialVoluntario = visitaMasReciente.getFullYear();
        trimestreHistorialVoluntario = Math.floor(visitaMasReciente.getMonth() / 3);
    } else {
        anioHistorialVoluntario = anioActual;
    }
    selector.value = String(anioHistorialVoluntario);
}

function actualizarVistaTrimestreHistorialVoluntario() {
    const trimestreClave = `volunteers.quarter${trimestreHistorialVoluntario + 1}`;
    document.getElementById("historial-voluntario-trimestre").textContent = t(trimestreClave);

    const visitasTrimestre = historialVoluntarioSeleccionado.filter((visita) => {
        const fecha = new Date(visita.fecha_hora);
        return fecha.getFullYear() === anioHistorialVoluntario
            && Math.floor(fecha.getMonth() / 3) === trimestreHistorialVoluntario;
    });
    document.getElementById("historial-voluntario-total").textContent =
        String(visitasTrimestre.length);
    document.getElementById("historial-voluntario-pasillero").textContent =
        String(visitasTrimestre.filter((visita) => visita.rol === "Pasillero").length);
    document.getElementById("historial-voluntario-voluntario").textContent =
        String(visitasTrimestre.filter((visita) => visita.rol === "Voluntario").length);
}

async function cargarVoluntarios() {
    const total = document.getElementById("total-voluntarios");
    total.textContent = "";
    mostrarEstadoTabla(t("volunteers.loading"));

    try {
        const response = await fetch(API_URL, {
            headers: obtenerHeadersAutorizacion(),
        });
        if (!response.ok) {
            throw new Error(await obtenerDetalleError(response));
        }

        const voluntarios = await response.json();
        voluntariosCargados = [...voluntarios].sort((a, b) => {
            const cedulaA = Number(String(a.cedula || "").replace(/\D/g, ""));
            const cedulaB = Number(String(b.cedula || "").replace(/\D/g, ""));
            return cedulaA - cedulaB;
        });
        renderizarVoluntarios();
    } catch (error) {
        console.error("Error al cargar voluntarios:", error);
        mostrarEstadoTabla(error.message || t("volunteers.loadError"), "danger", true);
    }
}

function mostrarEstadoInstituciones(mensaje, tipo = "muted") {
    const fila = document.createElement("tr");
    const celda = document.createElement("td");
    celda.colSpan = 3;
    celda.className = `text-center text-${tipo} py-3`;
    celda.textContent = mensaje;
    fila.appendChild(celda);
    document.getElementById("tabla-instituciones").replaceChildren(fila);
}

function renderizarInstituciones() {
    if (institucionesCargadas.length === 0) {
        mostrarEstadoInstituciones(t("institutions.empty"));
        return;
    }

    const filas = institucionesCargadas.map((institucion) => {
        const fila = document.createElement("tr");
        agregarCelda(fila, institucion.nombre_lugar, "fw-semibold");
        agregarCelda(fila, institucion.direccion || t("institutions.noAddress"));
        const acciones = document.createElement("td");
        acciones.className = "text-end";
        const botonEliminar = document.createElement("button");
        botonEliminar.type = "button";
        botonEliminar.className = "btn btn-sm btn-outline-danger";
        botonEliminar.title = t("institutions.deleteTitle");
        botonEliminar.setAttribute("aria-label", t("institutions.deleteLabel", { name: institucion.nombre_lugar }));
        botonEliminar.innerHTML = '<i class="bi bi-trash" aria-hidden="true"></i>';
        botonEliminar.addEventListener("click", () => eliminarInstitucion(institucion.id, institucion.nombre_lugar));
        acciones.appendChild(botonEliminar);
        fila.appendChild(acciones);
        return fila;
    });

    document.getElementById("tabla-instituciones").replaceChildren(...filas);
}

async function reenviarEnlaceContrasena(voluntarioId) {
    try {
        const response = await fetch(
            `${API_URL}/${voluntarioId}/reenviar-enlace-contrasena`,
            {
                method: "POST",
                headers: obtenerHeadersAutorizacion(),
            }
        );
        if (!response.ok) {
            throw new Error(await obtenerDetalleError(response));
        }
        alert(t("volunteers.passwordLinkSent"));
    } catch (error) {
        alert(error.message || t("volunteers.passwordLinkError"));
    }
}

async function cargarInstituciones() {
    mostrarEstadoInstituciones(t("institutions.loading"));

    try {
        const response = await fetch(INSTITUCIONES_URL, {
            headers: obtenerHeadersAutorizacion(),
        });
        if (!response.ok) {
            throw new Error(await obtenerDetalleError(response));
        }

        institucionesCargadas = await response.json();
        renderizarInstituciones();
    } catch (error) {
        console.error("Error al cargar instituciones:", error);
        mostrarEstadoInstituciones(error.message || t("institutions.loadError"), "danger");
    }
}

function mostrarEstadoCoordinadores(mensaje, tipo = "muted", permitirReintento = false) {
    const estado = document.createElement("p");
    estado.className = `text-center text-${tipo} py-3 mb-0 col-12`;
    estado.textContent = mensaje;
    if (permitirReintento) {
        const boton = document.createElement("button");
        boton.type = "button";
        boton.className = "btn btn-sm btn-outline-danger ms-2";
        boton.textContent = t("common.retry");
        boton.addEventListener("click", cargarCoordinadores);
        estado.append(" ", boton);
    }
    document.getElementById("tarjetas-coordinadores").replaceChildren(estado);
}

function renderizarCoordinadores() {
    const contenedor = document.getElementById("tarjetas-coordinadores");
    if (coordinadoresCargados.length === 0) {
        mostrarEstadoCoordinadores(t("coordinators.empty"));
        return;
    }

    const esCoordinador = localStorage.getItem("role") === "coordinador_general";
    const emailSesion = obtenerEmailSesion();
    const tarjetas = coordinadoresCargados.map((coordinador) => {
        const columna = document.createElement("div");
        columna.className = "col-md-6 col-xl-4";
        const tarjeta = document.createElement("article");
        tarjeta.className = "card h-100 border";
        const cuerpo = document.createElement("div");
        cuerpo.className = "card-body d-flex align-items-start gap-3";
        const icono = document.createElement("i");
        icono.className = "bi bi-person-circle text-danger fs-2";
        icono.setAttribute("aria-hidden", "true");
        const detalle = document.createElement("div");
        detalle.className = "min-w-0 flex-grow-1";
        const nombre = document.createElement("h3");
        nombre.className = "h6 fw-bold mb-1";
        nombre.textContent = [coordinador.nombre, coordinador.apellido].filter(Boolean).join(" ") || coordinador.email;
        const correo = document.createElement("a");
        correo.className = "small text-break";
        correo.href = `mailto:${coordinador.email}`;
        correo.textContent = coordinador.email;
        const etiqueta = document.createElement("div");
        etiqueta.className = "small text-muted mt-1";
        etiqueta.textContent = t("coordinators.role");
        detalle.append(nombre, correo, etiqueta);
        cuerpo.append(icono, detalle);

        if (esCoordinador && emailSesion && coordinador.email.toLowerCase() !== emailSesion.toLowerCase()) {
            const acciones = document.createElement("div");
            acciones.className = "ms-auto";
            const botonEliminar = document.createElement("button");
            botonEliminar.type = "button";
            botonEliminar.className = "btn btn-sm btn-outline-danger";
            botonEliminar.title = t("coordinators.deleteTitle");
            botonEliminar.setAttribute("aria-label", t("coordinators.deleteLabel", { name: nombre.textContent }));
            botonEliminar.innerHTML = '<i class="bi bi-trash" aria-hidden="true"></i>';
            botonEliminar.addEventListener("click", () => eliminarCoordinador(coordinador));
            acciones.appendChild(botonEliminar);
            cuerpo.appendChild(acciones);
        }

        tarjeta.appendChild(cuerpo);
        columna.appendChild(tarjeta);
        return columna;
    });
    contenedor.replaceChildren(...tarjetas);
}

async function cargarCoordinadores() {
    mostrarEstadoCoordinadores(t("coordinators.loading"));
    try {
        const response = await fetch(COORDINADORES_URL, {
            headers: obtenerHeadersUsuario(),
        });
        if (!response.ok) {
            throw new Error(await obtenerDetalleError(response));
        }
        coordinadoresCargados = await response.json();
        renderizarCoordinadores();
    } catch (error) {
        console.error("Error al cargar coordinadores:", error);
        mostrarEstadoCoordinadores(error.message || t("coordinators.loadError"), "danger", true);
    }
}

async function registrarCoordinador(event) {
    event.preventDefault();
    const formulario = event.currentTarget;
    const boton = document.getElementById("btn-guardar-coordinador");
    const error = document.getElementById("error-formulario-coordinador");
    error.hidden = true;
    boton.disabled = true;
    try {
        const response = await fetch(COORDINADORES_URL, {
            method: "POST",
            headers: obtenerHeadersAutorizacion({ "Content-Type": "application/json" }),
            body: JSON.stringify({
                nombre: document.getElementById("coordinador-nombre").value.trim(),
                apellido: document.getElementById("coordinador-apellido").value.trim(),
                email: document.getElementById("coordinador-email").value.trim(),
                password: document.getElementById("coordinador-password").value,
            }),
        });
        if (!response.ok) {
            throw new Error(await obtenerDetalleError(response));
        }
        formulario.reset();
        bootstrap.Modal.getOrCreateInstance(document.getElementById("modal-coordinador")).hide();
        await cargarCoordinadores();
    } catch (requestError) {
        error.textContent = requestError.message || t("coordinators.createError");
        error.hidden = false;
    } finally {
        boton.disabled = false;
    }
}

async function eliminarCoordinador(coordinador) {
    const nombre = [coordinador.nombre, coordinador.apellido].filter(Boolean).join(" ") || coordinador.email;
    if (!window.confirm(t("coordinators.deleteConfirm", { name: nombre }))) return;
    try {
        const response = await fetch(`${COORDINADORES_URL}${coordinador.id}`, {
            method: "DELETE",
            headers: obtenerHeadersAutorizacion(),
        });
        if (!response.ok) {
            throw new Error(await obtenerDetalleError(response));
        }
        await cargarCoordinadores();
    } catch (error) {
        window.alert(error.message || t("coordinators.deleteError"));
    }
}

async function registrarInstitucion(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const button = document.getElementById("btn-guardar-institucion");
    const error = document.getElementById("error-institucion");
    error.hidden = true;
    button.disabled = true;

    try {
        const response = await fetch(INSTITUCIONES_URL, {
            method: "POST",
            headers: obtenerHeadersAutorizacion({ "Content-Type": "application/json" }),
            body: JSON.stringify({
                nombre_lugar: document.getElementById("institucion-nombre").value.trim(),
                direccion: document.getElementById("institucion-direccion").value.trim() || null,
            }),
        });
        if (!response.ok) {
            throw new Error(await obtenerDetalleError(response));
        }

        form.reset();
        await cargarInstituciones();
    } catch (requestError) {
        error.textContent = requestError.message || t("institutions.createError");
        error.hidden = false;
    } finally {
        button.disabled = false;
    }
}

async function eliminarInstitucion(id, nombre) {
    if (!window.confirm(t("institutions.deleteConfirm", { name: nombre }))) return;

    try {
        const response = await fetch(`${INSTITUCIONES_URL}${id}`, {
            method: "DELETE",
            headers: obtenerHeadersAutorizacion(),
        });
        if (!response.ok) {
            throw new Error(await obtenerDetalleError(response));
        }
        await cargarInstituciones();
    } catch (error) {
        window.alert(error.message || t("institutions.deleteError"));
    }
}

async function eliminarVoluntario(id, nombre) {
    const confirmado = window.confirm(
        t("volunteers.deleteConfirm", { name: nombre }),
    );
    if (!confirmado) return;

    try {
        const response = await fetch(`${API_URL}/${id}`, {
            method: "DELETE",
            headers: obtenerHeadersAutorizacion(),
        });
        if (!response.ok) {
            throw new Error(await obtenerDetalleError(response));
        }

        await cargarVoluntarios();
        window.alert(t("volunteers.deleteSuccess"));
    } catch (error) {
        window.alert(error.message || t("volunteers.deleteError"));
    }
}

function prepararRegistroVoluntario() {
    voluntarioEditandoId = null;
    document.getElementById("form-voluntario").reset();
    const inputCedula = document.getElementById("input-cedula");
    inputCedula.value = "V-";
    inputCedula.setSelectionRange(2, 2);
    document.getElementById("titulo-modal-voluntario").innerHTML =
        `<i class="bi bi-person-plus-fill me-2" aria-hidden="true"></i>${t("volunteers.registerTitle")}`;
    document.getElementById("btn-guardar").innerHTML =
        `<i class="bi bi-check2 me-1" aria-hidden="true"></i>${t("common.save")}`;
    document.getElementById("error-formulario").hidden = true;
}

function prepararEdicion(voluntario) {
    voluntarioEditandoId = voluntario.id;
    document.getElementById("input-cedula").value = voluntario.cedula || "";
    document.getElementById("input-nombre").value = voluntario.nombre || "";
    document.getElementById("input-apellido").value = voluntario.apellido || "";
    document.getElementById("input-stage-name").value = voluntario.stage_name || "";
    document.getElementById("input-telefono").value = voluntario.telefono || "";
    document.getElementById("input-email").value = voluntario.email || "";
    document.getElementById("input-activo").checked = Boolean(voluntario.activo)
        && voluntario.estatus_operativo !== "Inactivo";
    document.getElementById("error-formulario").hidden = true;
    document.getElementById("titulo-modal-voluntario").innerHTML =
        `<i class="bi bi-pencil me-2" aria-hidden="true"></i>${t("volunteers.editFormTitle")}`;
    document.getElementById("btn-guardar").innerHTML =
        `<i class="bi bi-check2 me-1" aria-hidden="true"></i>${t("common.update")}`;
    bootstrap.Modal.getOrCreateInstance(document.getElementById("modal-voluntario")).show();
}

async function registrarVoluntario(event) {
    event.preventDefault();

    const formulario = event.currentTarget;
    const boton = document.getElementById("btn-guardar");
    const errorFormulario = document.getElementById("error-formulario");
    const esEdicion = voluntarioEditandoId !== null;
    const datosVoluntario = {
        cedula: document.getElementById("input-cedula").value.trim(),
        nombre: document.getElementById("input-nombre").value.trim(),
        apellido: document.getElementById("input-apellido").value.trim(),
        stage_name: document.getElementById("input-stage-name").value.trim() || null,
        telefono: document.getElementById("input-telefono").value.trim(),
        email: document.getElementById("input-email").value.trim(),
        activo: document.getElementById("input-activo").checked,
    };

    errorFormulario.hidden = true;
    boton.disabled = true;
    boton.innerHTML = `<span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>${esEdicion ? t("common.updating") : t("common.adding")}`;

    try {
        const url = esEdicion ? `${API_URL}/${voluntarioEditandoId}` : API_URL;
        const response = await fetch(url, {
            method: esEdicion ? "PUT" : "POST",
            headers: obtenerHeadersAutorizacion({ "Content-Type": "application/json" }),
            body: JSON.stringify(datosVoluntario),
        });
        if (!response.ok) {
            throw new Error(await obtenerDetalleError(response));
        }

        if (esEdicion) {
            await response.json();
            voluntarioEditandoId = null;
            document.getElementById("resultado-actualizacion").hidden = false;
        } else {
            const creado = await response.json();
            document.getElementById("credencial-email").textContent = creado.email;
            const descripcion = document.querySelector(
                "#resultado-registro [data-i18n='volunteers.credentialsDescription']",
            );
            const claveDescripcion = creado.cuenta_asociada_a_coordinador === true
                ? "volunteers.linkedCoordinatorDescription"
                : "volunteers.credentialsDescription";
            descripcion.dataset.i18n = claveDescripcion;
            descripcion.textContent = t(claveDescripcion);
            document.getElementById("resultado-registro").hidden = false;
        }
        formulario.reset();
        bootstrap.Modal.getOrCreateInstance(document.getElementById("modal-voluntario")).hide();
        await cargarVoluntarios();
    } catch (error) {
        errorFormulario.textContent = error.message || t("volunteers.createError");
        errorFormulario.hidden = false;
    } finally {
        boton.disabled = false;
        boton.innerHTML = voluntarioEditandoId === null
            ? `<i class="bi bi-check2 me-1" aria-hidden="true"></i>${t("common.save")}`
            : `<i class="bi bi-check2 me-1" aria-hidden="true"></i>${t("common.update")}`;
    }
}