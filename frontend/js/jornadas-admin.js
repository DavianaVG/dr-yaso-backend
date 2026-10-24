const ADMIN_API_URL = "/api";
let institucionesJornada = [];
let voluntariosJornada = [];
let jornadasAdmin = [];

document.addEventListener("DOMContentLoaded", () => {
    if (!verificarAccesoCoordinador()) return;

    document.getElementById("form-jornada").addEventListener("submit", crearJornada);
    document.addEventListener("dr-yaso-language-change", actualizarInterfazIdioma);
    cargarDatosFormulario();
});

function verificarAccesoCoordinador() {
    const token = localStorage.getItem("token");
    const role = localStorage.getItem("role");
    if (token && role === "coordinador_general") return true;

    window.location.replace("index.html?action=login");
    return false;
}

function obtenerHeadersCoordinador() {
    const token = localStorage.getItem("token");
    if (!token || localStorage.getItem("role") !== "coordinador_general") {
        throw new Error(t("journeys.loadError"));
    }
    return {
        Authorization: `Bearer ${token}`,
        "ngrok-skip-browser-warning": "69420",
        "Content-Type": "application/json",
    };
}

async function leerRespuesta(response) {
    if (response.ok) return response.json();
    if (response.status === 401 || response.status === 403) {
        localStorage.removeItem("token");
        localStorage.removeItem("role");
        window.location.replace("index.html?action=login");
    }

    let detail;
    try {
        const data = await response.json();
        detail = typeof data.detail === "string"
            ? data.detail
            : data.detail?.map((item) => item.msg).join(" ");
    } catch {
        detail = null;
    }
    throw new Error(detail || t("journeys.requestError", { status: response.status }));
}

function mostrarMensaje(texto, tipo = "info") {
    const mensaje = document.getElementById("mensaje-jornadas");
    mensaje.className = `alert alert-${tipo}`;
    mensaje.textContent = texto;
    mensaje.hidden = false;
}

async function cargarDatosFormulario() {
    const headers = obtenerHeadersCoordinador();
    try {
        const [institucionesResponse, voluntariosResponse, jornadasResponse] = await Promise.all([
            fetch(`${ADMIN_API_URL}/instituciones/`, { headers }),
            fetch(`${ADMIN_API_URL}/voluntarios`, { headers }),
            fetch(`${ADMIN_API_URL}/jornadas/`, { headers }),
        ]);
        [institucionesJornada, voluntariosJornada, jornadasAdmin] = await Promise.all([
            leerRespuesta(institucionesResponse),
            leerRespuesta(voluntariosResponse),
            leerRespuesta(jornadasResponse),
        ]);
        llenarSelectores();
        renderizarJornadas();
        habilitarFormulario();
    } catch (error) {
        console.error("No se pudieron cargar los datos de jornadas:", error);
        mostrarMensaje(error.message || t("journeys.loadError"), "danger");
        renderizarJornadas();
    }
}

function llenarSelectores() {
    const selectorInstitucion = document.getElementById("jornada-institucion");
    const selectorPasillero = document.getElementById("jornada-pasillero");
    const institucionSeleccionada = selectorInstitucion.value;
    const pasilleroSeleccionado = selectorPasillero.value;
    selectorInstitucion.replaceChildren(new Option(t("journeys.selectInstitution"), ""));
    selectorPasillero.replaceChildren(new Option(t("journeys.selectPasillero"), ""));

    institucionesJornada.filter((item) => item.is_active).forEach((institucion) => {
        selectorInstitucion.add(new Option(institucion.nombre_lugar, institucion.id));
    });
    voluntariosJornada.filter(
        (item) => item.activo && item.estatus_operativo === "Activo" && item.user_id !== null
    ).forEach((voluntario) => {
        const nombre = [voluntario.nombre, voluntario.apellido].filter(Boolean).join(" ");
        selectorPasillero.add(new Option(nombre, voluntario.id));
    });
    selectorInstitucion.value = institucionSeleccionada;
    selectorPasillero.value = pasilleroSeleccionado;
}

function habilitarFormulario() {
    const hayCatalogos = institucionesJornada.some((item) => item.is_active)
        && voluntariosJornada.some(
            (item) => item.activo && item.estatus_operativo === "Activo" && item.user_id !== null
        );
    ["jornada-institucion", "jornada-fecha-hora", "jornada-pasillero", "jornada-instrucciones"]
        .forEach((id) => {
            document.getElementById(id).disabled = !hayCatalogos;
        });
    document.getElementById("btn-crear-jornada").disabled = !hayCatalogos;

    if (!hayCatalogos) {
        mostrarMensaje(t("journeys.catalogEmpty"), "warning");
    }
}

function actualizarInterfazIdioma() {
    llenarSelectores();
    renderizarJornadas();
}

async function crearJornada(event) {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.reportValidity()) return;

    const boton = document.getElementById("btn-crear-jornada");
    const textoBoton = boton.querySelector("span");
    boton.disabled = true;
    textoBoton.textContent = t("journeys.creating");

    try {
        const response = await fetch(`${ADMIN_API_URL}/jornadas/`, {
            method: "POST",
            headers: {
                ...obtenerHeadersCoordinador(),
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                fecha_hora: document.getElementById("jornada-fecha-hora").value,
                lugar_id: Number(document.getElementById("jornada-institucion").value),
                Pasillero_id: Number(document.getElementById("jornada-pasillero").value),
                instrucciones_convocatoria:
                    document.getElementById("jornada-instrucciones").value.trim() || null,
            }),
        });
        await leerRespuesta(response);
        form.reset();
        mostrarMensaje(t("journeys.createSuccess"), "success");
        await cargarJornadas();
    } catch (error) {
        console.error("No se pudo crear la jornada:", error);
        mostrarMensaje(error.message || t("journeys.formError"), "danger");
    } finally {
        boton.disabled = false;
        textoBoton.textContent = t("journeys.create");
    }
}

async function cargarJornadas() {
    const response = await fetch(`${ADMIN_API_URL}/jornadas/`, {
        headers: obtenerHeadersCoordinador(),
    });
    jornadasAdmin = await leerRespuesta(response);
    renderizarJornadas();
}

function agregarCelda(fila, texto) {
    const celda = document.createElement("td");
    celda.textContent = texto;
    fila.appendChild(celda);
    return celda;
}

function renderizarJornadas() {
    const tbody = document.getElementById("tabla-jornadas-admin");
    if (!tbody) return;
    if (jornadasAdmin.length === 0) {
        const fila = document.createElement("tr");
        const celda = document.createElement("td");
        celda.colSpan = 5;
        celda.className = "text-center text-muted py-4";
        celda.textContent = t("journeys.empty");
        fila.appendChild(celda);
        tbody.replaceChildren(fila);
        return;
    }

    const locale = I18n.getLanguage() === "es" ? "es-ES" : "en-US";
    const filas = [...jornadasAdmin]
        .sort((a, b) => new Date(b.fecha_hora) - new Date(a.fecha_hora))
        .map((jornada) => {
            const fila = document.createElement("tr");
            agregarCelda(fila, new Date(jornada.fecha_hora).toLocaleString(locale));
            agregarCelda(
                fila,
                institucionesJornada.find((item) => item.id === jornada.lugar_id)?.nombre_lugar
                    || t("journeys.columnInstitution")
            );
            const pasillero = voluntariosJornada.find(
                (item) => item.id === jornada.Pasillero_id
            );
            agregarCelda(
                fila,
                pasillero
                    ? [pasillero.nombre, pasillero.apellido].filter(Boolean).join(" ")
                    : "—"
            );

            const estado = document.createElement("td");
            const badge = document.createElement("span");
            badge.className = `badge ${
                jornada.estado === "programada" ? "bg-primary" :
                    jornada.estado === "pospuesta" ? "bg-warning text-dark" :
                        jornada.estado === "realizada" ? "bg-success" : "bg-secondary"
            }`;
            badge.textContent = jornada.estado === "programada"
                ? t("convocations.scheduled")
                : jornada.estado === "pospuesta"
                    ? t("journeys.postponed")
                    : jornada.estado === "realizada"
                        ? t("journeys.completed")
                        : jornada.estado;
            estado.appendChild(badge);
            fila.appendChild(estado);

            const acciones = document.createElement("td");
            acciones.className = "text-end";
            const grupoAcciones = document.createElement("div");
            grupoAcciones.className = "d-inline-flex gap-2";
            if (jornada.estado === "programada" || jornada.estado === "pospuesta") {
                const boton = document.createElement("button");
                boton.type = "button";
                boton.className = "btn btn-sm btn-outline-warning";
                boton.textContent = t("journeys.postpone");
                boton.addEventListener("click", () => posponerJornada(jornada.id, boton));
                grupoAcciones.appendChild(boton);

                const botonCancelar = document.createElement("button");
                botonCancelar.type = "button";
                botonCancelar.className = "btn btn-sm btn-outline-danger";
                botonCancelar.innerHTML = `<i class="bi bi-x-circle me-1" aria-hidden="true"></i>${t("journeys.cancel")}`;
                botonCancelar.addEventListener("click", () => cancelarJornada(jornada.id, botonCancelar));
                grupoAcciones.appendChild(botonCancelar);
            }
            const botonEliminar = document.createElement("button");
            botonEliminar.type = "button";
            botonEliminar.className = "btn btn-sm btn-outline-danger";
            botonEliminar.title = t("journeys.delete");
            botonEliminar.setAttribute("aria-label", t("journeys.deleteLabel", { id: jornada.id }));
            botonEliminar.innerHTML = '<i class="bi bi-trash" aria-hidden="true"></i>';
            botonEliminar.addEventListener(
                "click",
                () => eliminarJornada(jornada.id, botonEliminar),
            );
            grupoAcciones.appendChild(botonEliminar);
            if (grupoAcciones.childElementCount > 0) {
                acciones.appendChild(grupoAcciones);
            } else {
                acciones.textContent = "—";
            }
            fila.appendChild(acciones);
            return fila;
        });
    tbody.replaceChildren(...filas);
}

async function posponerJornada(jornadaId, boton) {
    boton.disabled = true;
    boton.textContent = t("journeys.postponing");
    try {
        const response = await fetch(`${ADMIN_API_URL}/jornadas/${jornadaId}`, {
            method: "PATCH",
            headers: {
                ...obtenerHeadersCoordinador(),
                "Content-Type": "application/json",
            },
            body: JSON.stringify({ estado: "pospuesta" }),
        });
        await leerRespuesta(response);
        mostrarMensaje(t("journeys.postponeSuccess"), "success");
        await cargarJornadas();
    } catch (error) {
        console.error("No se pudo posponer la jornada:", error);
        mostrarMensaje(error.message || t("journeys.loadError"), "danger");
        boton.disabled = false;
        boton.textContent = t("journeys.postpone");
    }
}

async function cancelarJornada(jornadaId, boton) {
    if (!window.confirm(t("journeys.cancelConfirm"))) return;

    boton.disabled = true;
    try {
        const response = await fetch(`${ADMIN_API_URL}/jornadas/${jornadaId}`, {
            method: "PATCH",
            headers: {
                ...obtenerHeadersCoordinador(),
                "Content-Type": "application/json",
            },
            body: JSON.stringify({ estado: "cancelada" }),
        });
        await leerRespuesta(response);
        mostrarMensaje(t("journeys.cancelSuccess"), "success");
        await cargarJornadas();
    } catch (error) {
        console.error("No se pudo cancelar la jornada:", error);
        mostrarMensaje(error.message || t("journeys.cancelError"), "danger");
        boton.disabled = false;
    }
}

async function eliminarJornada(jornadaId, boton) {
    if (!window.confirm(t("journeys.deleteConfirm", { id: jornadaId }))) return;

    boton.disabled = true;
    try {
        const response = await fetch(`${ADMIN_API_URL}/jornadas/${jornadaId}`, {
            method: "DELETE",
            headers: obtenerHeadersCoordinador(),
        });
        await leerRespuesta(response);
        mostrarMensaje(t("journeys.deleteSuccess"), "success");
        await cargarJornadas();
    } catch (error) {
        console.error("No se pudo eliminar la jornada:", error);
        mostrarMensaje(error.message || t("journeys.deleteError"), "danger");
        boton.disabled = false;
    }
}
