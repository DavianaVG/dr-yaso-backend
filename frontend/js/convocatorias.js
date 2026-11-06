const API_JORNADAS_URL = "/api/jornadas";
const API_VOLUNTARIOS_URL = "/api/voluntarios";
const API_HISTORIAL_URL = "/api/voluntario/historial";
const API_EXPORTAR_HISTORIAL_URL = "/api/reportes/voluntario/historial";
let convocatorias = [];
let historialJornadas = [];
let estadoHistorial = "loading";
const fechaActualHistorial = new Date();
let trimestreHistorial = Math.floor(fechaActualHistorial.getMonth() / 3);
let anioHistorial = fechaActualHistorial.getFullYear();
let convocatoriaExpiryTimer = null;
let consultandoAccesoPasillero = false;
let idsJornadasPasillero = null;

function obtenerHeadersApi(headers = {}) {
    return {
        ...headers,
        "ngrok-skip-browser-warning": "69420",
        "Content-Type": "application/json",
    };
}

document.addEventListener("DOMContentLoaded", () => {
    const token = localStorage.getItem("token");
    const role = localStorage.getItem("role");
    if (!token || !["voluntario", "coordinador_general"].includes(role)) {
        window.location.href = "index.html?action=login";
        return;
    }
    document.getElementById("nav-voluntarios-cg").hidden =
        role !== "coordinador_general";

    document.getElementById("btn-recargar-convocatorias").addEventListener(
        "click",
        cargarConvocatorias
    );
    document.getElementById("acceso-panel-pasillero").addEventListener(
        "click",
        alternarPanelPasillero,
    );
    document.getElementById("btn-exportar-historial-pdf").addEventListener(
        "click",
        () => exportarHistorial("pdf")
    );
    document.getElementById("btn-exportar-historial-excel").addEventListener(
        "click",
        () => exportarHistorial("excel")
    );
    document.getElementById("historial-trimestre-anterior").addEventListener(
        "click",
        () => cambiarTrimestreHistorial(-1)
    );
    document.getElementById("historial-trimestre-siguiente").addEventListener(
        "click",
        () => cambiarTrimestreHistorial(1)
    );
    document.addEventListener("dr-yaso-language-change", () => {
        renderizarConvocatorias();
        renderizarHistorial();
    });
    cargarAccesoPanelPasillero();
    cargarPerfil();
    cargarHistorial();
    cargarConvocatorias();
    window.setInterval(cargarAccesoPanelPasillero, 15000);
    document.addEventListener("visibilitychange", () => {
        if (document.visibilityState === "visible") cargarAccesoPanelPasillero();
    });
});

async function cargarAccesoPanelPasillero() {
    if (consultandoAccesoPasillero || document.visibilityState !== "visible") return;
    consultandoAccesoPasillero = true;
    try {
        const response = await fetch(`${API_JORNADAS_URL}/mis-asignaciones`, {
            headers: obtenerHeadersApi({
                Authorization: "Bearer " + localStorage.getItem("token"),
            }),
        });
        if (!response.ok) {
            console.error("No se pudo verificar el acceso al panel de pasillero:", response.status);
            return;
        }
        const jornadasAsignadas = await response.json();
        const acceso = document.getElementById("acceso-panel-pasillero");
        const panel = document.getElementById("panel-control-pasillero");
        const iframe = document.getElementById("iframe-panel-pasillero");
        const nuevosIds = jornadasAsignadas
            .map((jornada) => jornada.id)
            .sort((a, b) => a - b)
            .join(",");
        const asignacionesCambiaron = idsJornadasPasillero !== nuevosIds;
        idsJornadasPasillero = nuevosIds;
        acceso.hidden = jornadasAsignadas.length === 0;
        if (jornadasAsignadas.length === 0) {
            panel.hidden = true;
            acceso.setAttribute("aria-expanded", "false");
        } else if (!iframe.hasAttribute("src") || asignacionesCambiaron) {
            iframe.src = iframe.dataset.src;
        }
    } catch (error) {
        console.error("No se pudo verificar el acceso al panel de pasillero:", error);
    } finally {
        consultandoAccesoPasillero = false;
    }
}

function alternarPanelPasillero() {
    const boton = document.getElementById("acceso-panel-pasillero");
    const panel = document.getElementById("panel-control-pasillero");
    panel.hidden = !panel.hidden;
    boton.setAttribute("aria-expanded", String(!panel.hidden));
}

function mostrarEstadoConvocatorias(clave, tipo = "info") {
    const estado = document.getElementById("estado-convocatorias");
    estado.className = `alert alert-${tipo}`;
    estado.textContent = t(clave);
    estado.hidden = false;
}

function mostrarEstadoPerfil(clave, tipo = "info") {
    const estado = document.getElementById("estado-perfil");
    estado.className = `alert alert-${tipo} py-2`;
    estado.textContent = t(clave);
    estado.hidden = false;
}

async function cargarPerfil() {
    try {
        const response = await fetch(`${API_VOLUNTARIOS_URL}/me`, {
            headers: obtenerHeadersApi({
                Authorization: "Bearer " + localStorage.getItem("token"),
            }),
        });
        const perfil = await response.json().catch(() => ({}));
        if (!response.ok) {
            if (response.status === 401) {
                localStorage.removeItem("token");
                localStorage.removeItem("role");
                window.location.href = "index.html?action=login";
                return;
            }
            throw new Error(perfil.detail || t("volunteerPortal.profileLoadError"));
        }

        document.getElementById("perfil-nombre").textContent = perfil.nombre;
        document.getElementById("perfil-apellido").textContent = perfil.apellido;
        document.getElementById("perfil-cedula").textContent = perfil.cedula;
        document.getElementById("perfil-stage-name").textContent =
            perfil.stage_name || t("volunteerPortal.notProvided");
        document.getElementById("perfil-email").textContent = perfil.email;
        document.getElementById("perfil-telefono").textContent = perfil.telefono;
        document.getElementById("datos-perfil").hidden = false;
        document.getElementById("estado-perfil").hidden = true;
    } catch (error) {
        console.error("No se pudo cargar el perfil del voluntario:", error);
        mostrarEstadoPerfil(error.message || "volunteerPortal.profileLoadError", "danger");
    }
}

async function cargarHistorial() {
    const estado = document.getElementById("estado-historial");
    estado.className = "alert alert-info py-2";
    estado.textContent = t("volunteerPortal.historyLoading");
    estado.hidden = false;
    try {
        const response = await fetch(API_HISTORIAL_URL, {
            headers: obtenerHeadersApi({
                Authorization: "Bearer " + localStorage.getItem("token"),
            }),
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            if (response.status === 401) {
                localStorage.removeItem("token");
                localStorage.removeItem("role");
                window.location.href = "index.html?action=login";
                return;
            }
            throw new Error(data.detail || t("volunteerPortal.historyLoadError"));
        }
        if (
            !Array.isArray(data)
            || data.some((jornada) => !["Pasillero", "Voluntario"].includes(jornada.rol))
        ) {
            throw new Error(t("volunteerPortal.historyLoadError"));
        }
        historialJornadas = data;
        estadoHistorial = data.length ? "data" : "empty";
    } catch (error) {
        console.error("No se pudo cargar el historial del voluntario:", error);
        estadoHistorial = "error";
    }
    renderizarHistorial();
}

function renderizarHistorial() {
    const estado = document.getElementById("estado-historial");
    const tabla = document.getElementById("tabla-historial");
    const filas = document.getElementById("filas-historial");
    const resumen = document.getElementById("resumen-trimestral-historial");
    if (!estado || !tabla || !filas || !resumen) return;
    document.getElementById("acciones-exportar-historial").hidden =
        estadoHistorial !== "data" || historialJornadas.length === 0;
    filas.replaceChildren();

    const estadoClaves = {
        loading: ["volunteerPortal.historyLoading", "info"],
        error: ["volunteerPortal.historyLoadError", "danger"],
    };
    if (estadoHistorial === "loading" || estadoHistorial === "error") {
        resumen.hidden = true;
        tabla.hidden = true;
        const [clave, tipo] = estadoClaves[estadoHistorial];
        estado.className = `alert alert-${tipo} py-2`;
        estado.textContent = t(clave);
        estado.hidden = false;
        return;
    }

    resumen.hidden = false;
    estado.hidden = true;
    const language = I18n.getLanguage();
    const locale = language === "es" ? "es-ES" : "en-US";
    const trimestreClave = `volunteerPortal.quarter${trimestreHistorial + 1}`;
    document.getElementById("historial-trimestre-titulo").textContent =
        `${t(trimestreClave)} ${anioHistorial}`;

    const jornadasTrimestre = historialJornadas.filter((jornada) => {
        const fecha = new Date(jornada.fecha_hora);
        return fecha.getFullYear() === anioHistorial
            && Math.floor(fecha.getMonth() / 3) === trimestreHistorial;
    });
    const visitasPasillero = jornadasTrimestre.filter(
        (jornada) => jornada.rol === "Pasillero"
    ).length;
    const visitasVoluntario = jornadasTrimestre.filter(
        (jornada) => jornada.rol === "Voluntario"
    ).length;
    document.getElementById("historial-total-visitas").textContent =
        String(jornadasTrimestre.length);
    document.getElementById("historial-visitas-pasillero").textContent =
        String(visitasPasillero);
    document.getElementById("historial-visitas-voluntario").textContent =
        String(visitasVoluntario);

    if (jornadasTrimestre.length === 0) {
        estado.className = "alert alert-secondary py-2";
        estado.textContent = t("volunteerPortal.historyEmpty");
        estado.hidden = false;
        tabla.hidden = true;
        return;
    }

    estado.hidden = true;
    tabla.hidden = false;
    const dateFormatter = new Intl.DateTimeFormat(locale, {
        dateStyle: "medium",
        timeStyle: "short",
    });
    const statusKeys = {
        programada: "convocations.scheduled",
        pospuesta: "convocations.postponed",
        realizada: "volunteerPortal.statusCompleted",
        cancelada: "volunteerPortal.statusCancelled",
    };

    jornadasTrimestre.forEach((jornada) => {
        const fila = document.createElement("tr");
        [
            dateFormatter.format(new Date(jornada.fecha_hora)),
            jornada.institucion,
            jornada.rol,
            t(statusKeys[jornada.estatus] || "volunteerPortal.statusUnknown"),
        ].forEach((valor) => {
            const celda = document.createElement("td");
            celda.textContent = valor;
            fila.append(celda);
        });
        filas.append(fila);
    });
}

function cambiarTrimestreHistorial(direccion) {
    trimestreHistorial += direccion;
    if (trimestreHistorial < 0) {
        trimestreHistorial = 3;
        anioHistorial -= 1;
    } else if (trimestreHistorial > 3) {
        trimestreHistorial = 0;
        anioHistorial += 1;
    }
    renderizarHistorial();
}

async function exportarHistorial(formato) {
    const estado = document.getElementById("estado-exportacion-historial");
    estado.hidden = true;
    try {
        const response = await fetch(`${API_EXPORTAR_HISTORIAL_URL}/${formato}`, {
            headers: obtenerHeadersApi({
                Authorization: "Bearer " + localStorage.getItem("token"),
            }),
        });
        if (!response.ok) {
            if (response.status === 401) {
                localStorage.removeItem("token");
                localStorage.removeItem("role");
                window.location.href = "index.html?action=login";
                return;
            }
            const error = await response.json().catch(() => ({}));
            throw new Error(
                error.detail || t("volunteerPortal.historyExportError")
            );
        }

        const archivo = await response.blob();
        const url = URL.createObjectURL(archivo);
        const enlace = document.createElement("a");
        enlace.href = url;
        enlace.download = `mi_historial_jornadas.${formato === "excel" ? "xlsx" : "pdf"}`;
        document.body.appendChild(enlace);
        enlace.click();
        enlace.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
        console.error(`No se pudo exportar el historial (${formato}):`, error);
        estado.className = "alert alert-danger py-2";
        estado.textContent = error.message || t("volunteerPortal.historyExportError");
        estado.hidden = false;
    }
}

async function cargarConvocatorias() {
    const token = localStorage.getItem("token");
    const estado = document.getElementById("estado-convocatorias");
    estado.className = "alert alert-info";
    estado.textContent = t("convocations.loading");
    estado.hidden = false;

    try {
        const response = await fetch(`${API_JORNADAS_URL}/activas`, {
            headers: obtenerHeadersApi({ Authorization: `Bearer ${token}` }),
        });
        if (!response.ok) {
            if (response.status === 401) {
                localStorage.removeItem("token");
                localStorage.removeItem("role");
                window.location.href = "index.html?action=login";
                return;
            }
            const data = await response.json().catch(() => ({}));
            throw new Error(data.detail || t("common.errorHttp", { status: response.status }));
        }

        convocatorias = await response.json();
        renderizarConvocatorias();
    } catch (error) {
        console.error("No se pudieron cargar las convocatorias:", error);
        document.getElementById("grid-convocatorias").replaceChildren();
        mostrarEstadoConvocatorias("convocations.loadError", "danger");
    }
}

function renderizarConvocatorias() {
    const grid = document.getElementById("grid-convocatorias");
    if (!grid) return;
    window.clearTimeout(convocatoriaExpiryTimer);
    grid.replaceChildren();

    if (convocatorias.length === 0) {
        mostrarEstadoConvocatorias("convocations.empty", "secondary");
        return;
    }

    document.getElementById("estado-convocatorias").hidden = true;
    const language = I18n.getLanguage();
    const locale = language === "es" ? "es-ES" : "en-US";
    const dateFormatter = new Intl.DateTimeFormat(locale, {
        dateStyle: "long",
        timeStyle: "short",
    });

    convocatorias.forEach((convocatoria) => {
        const expirada = convocatoria.expirada
            || new Date(convocatoria.fecha_hora).getTime() < Date.now();
        const columna = document.createElement("div");
        columna.className = "col-12 col-md-6 col-lg-4";

        const tarjeta = document.createElement("article");
        tarjeta.className = "card h-100 border-0 shadow-sm";
        const cuerpo = document.createElement("div");
        cuerpo.className = "card-body d-flex flex-column";

        const estado = document.createElement("span");
        estado.className = `badge align-self-start mb-2 ${
            convocatoria.estado === "pospuesta" ? "bg-warning text-dark" : "bg-primary"
        }`;
        estado.textContent = convocatoria.estado === "pospuesta"
            ? t("convocations.postponed")
            : t("convocations.scheduled");
        if (expirada) {
            estado.className = "badge align-self-start mb-2 bg-secondary";
            estado.textContent = t("convocations.expired");
        }

        const titulo = document.createElement("h2");
        titulo.className = "h5 card-title text-dark";
        titulo.textContent = convocatoria.nombre_institucion;

        const fecha = document.createElement("p");
        fecha.className = "card-text text-muted mb-2";
        const iconoFecha = document.createElement("i");
        iconoFecha.className = "bi bi-calendar-event me-2";
        iconoFecha.setAttribute("aria-hidden", "true");
        fecha.append(iconoFecha, `${t("convocations.date")}: ${dateFormatter.format(new Date(convocatoria.fecha_hora))}`);

        const pasillero = document.createElement("p");
        pasillero.className = "card-text text-muted mb-2";
        const iconoPasillero = document.createElement("i");
        iconoPasillero.className = "bi bi-person-badge me-2";
        iconoPasillero.setAttribute("aria-hidden", "true");
        pasillero.append(
            iconoPasillero,
            `${t("convocations.lead")}: ${convocatoria.nombre_pasillero || t("convocations.unassigned")}`
        );

        cuerpo.append(estado, titulo, fecha, pasillero);
        if (convocatoria.instrucciones) {
            const instrucciones = document.createElement("p");
            instrucciones.className = "small bg-light p-2 rounded mt-2 mb-3";
            instrucciones.textContent = convocatoria.instrucciones;
            cuerpo.appendChild(instrucciones);
        }

        if (convocatoria.confirmada || convocatoria.rechazada) {
            const respuesta = document.createElement("p");
            respuesta.className = `small fw-semibold mb-2 ${
                convocatoria.confirmada ? "text-success" : "text-danger"
            }`;
            respuesta.textContent = convocatoria.confirmada
                ? t("convocations.confirmed")
                : t("convocations.rejected");
            cuerpo.appendChild(respuesta);
        }

        const acciones = document.createElement("div");
        acciones.className = "d-grid gap-2 mt-auto";
        const botonConfirmar = document.createElement("button");
        botonConfirmar.type = "button";
        botonConfirmar.className = `btn w-100 ${
            convocatoria.confirmada ? "btn-confirmar-asistencia-confirmada" : "btn-confirmar-asistencia"
        }`;
        botonConfirmar.disabled = convocatoria.confirmada || expirada;
        botonConfirmar.textContent = convocatoria.confirmada
            ? t("convocations.confirmed")
            : expirada
                ? t("convocations.expired")
            : t("convocations.confirm");
        botonConfirmar.addEventListener(
            "click",
            () => responderConvocatoria(convocatoria.id, "asistencia", botonConfirmar)
        );

        const botonRechazar = document.createElement("button");
        botonRechazar.type = "button";
        botonRechazar.className = `btn w-100 ${
            convocatoria.rechazada ? "btn-rechazar-asistencia-rechazada" : "btn-rechazar-asistencia"
        }`;
        botonRechazar.disabled = convocatoria.rechazada || expirada;
        botonRechazar.textContent = convocatoria.rechazada
            ? t("convocations.rejected")
            : expirada
                ? t("convocations.expired")
            : t("convocations.reject");
        botonRechazar.addEventListener(
            "click",
            () => responderConvocatoria(convocatoria.id, "rechazar", botonRechazar)
        );
        acciones.append(botonConfirmar, botonRechazar);
        cuerpo.appendChild(acciones);
        tarjeta.appendChild(cuerpo);
        columna.appendChild(tarjeta);
        grid.appendChild(columna);
    });
    programarExpiracionConvocatoria();
}

function programarExpiracionConvocatoria() {
    const ahora = Date.now();
    const siguienteExpiracion = convocatorias
        .filter((convocatoria) => !convocatoria.expirada)
        .map((convocatoria) => new Date(convocatoria.fecha_hora).getTime())
        .filter((fechaHora) => fechaHora >= ahora)
        .sort((a, b) => a - b)[0];
    if (siguienteExpiracion === undefined) return;

    const maxDelay = 2_147_483_647;
    const delay = Math.min(Math.max(0, siguienteExpiracion - ahora), maxDelay);
    convocatoriaExpiryTimer = window.setTimeout(renderizarConvocatorias, delay);
}

async function responderConvocatoria(jornadaId, accion, boton) {
    const token = localStorage.getItem("token");
    if (!token) {
        window.location.href = "index.html?action=login";
        return;
    }

    const convocatoria = convocatorias.find((item) => item.id === jornadaId);
    if (
        convocatoria
        && new Date(convocatoria.fecha_hora).getTime() < Date.now()
    ) {
        convocatoria.expirada = true;
        renderizarConvocatorias();
        window.alert(t("convocations.expired"));
        return;
    }

    boton.disabled = true;
    try {
        const response = await fetch(`${API_JORNADAS_URL}/${jornadaId}/${accion}`, {
            method: "POST",
            headers: obtenerHeadersApi({ Authorization: `Bearer ${token}` }),
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            if (response.status === 410 && convocatoria) {
                convocatoria.expirada = true;
                renderizarConvocatorias();
            }
            throw new Error(data.detail || t(
                accion === "rechazar"
                    ? "convocations.rejectError"
                    : "convocations.confirmError"
            ));
        }
        if (convocatoria) {
            convocatoria.confirmada = Boolean(data.confirmada);
            convocatoria.rechazada = Boolean(data.rechazada);
        }
        renderizarConvocatorias();
    } catch (error) {
        console.error("No se pudo guardar la respuesta a la convocatoria:", error);
        const claveError = accion === "rechazar"
            ? "convocations.rejectError"
            : "convocations.confirmError";
        window.alert(error.message || t(claveError));
        boton.disabled = false;
    }
}
