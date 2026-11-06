const API_JORNADAS_PASILLO_URL = "/api/jornadas";
const API_REPORTES_PASILLO_URL = "/api/reportes/jornadas";
const CAMPOS_INFORME = [
    "pacientes_ninos",
    "pacientes_adultos",
    "acompanantes",
    "personal_medico",
    "personal_apoyo",
    "pisos_visitados",
    "emergencia_registrada",
    "observaciones",
];

let jornadasAsignadas = [];
let jornadaActual = null;

document.addEventListener("DOMContentLoaded", () => {
    if (!localStorage.getItem("token") || ![
        "voluntario",
        "coordinador_general",
    ].includes(localStorage.getItem("role"))) {
        window.location.href = "index.html?action=login";
        return;
    }

    document.getElementById("selector-jornada").addEventListener("change", cargarControlJornada);
    document.getElementById("form-informe").addEventListener("submit", guardarInforme);
    document.getElementById("btn-exportar-excel").addEventListener("click", () => exportarInforme("excel"));
    document.getElementById("btn-exportar-pdf").addEventListener("click", () => exportarInforme("pdf"));
    document.addEventListener("dr-yaso-language-change", renderizarJornada);
    cargarJornadasAsignadas();
});

function obtenerHeadersJson() {
    return {
        Authorization: `Bearer ${localStorage.getItem("token")}`,
        "ngrok-skip-browser-warning": "69420",
        "Content-Type": "application/json",
    };
}

async function procesarRespuesta(response) {
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        if (response.status === 401) {
            localStorage.removeItem("token");
            localStorage.removeItem("role");
            window.location.href = "index.html?action=login";
        }
        throw new Error(data.detail || t("lead.requestError", { status: response.status }));
    }
    return data;
}

function mostrarEstado(clave, tipo = "info") {
    const estado = document.getElementById("estado-pasillero");
    estado.className = `alert alert-${tipo}`;
    estado.textContent = t(clave);
    estado.hidden = false;
}

async function cargarJornadasAsignadas() {
    try {
        const response = await fetch(`${API_JORNADAS_PASILLO_URL}/mis-asignaciones`, {
            headers: obtenerHeadersJson(),
        });
        jornadasAsignadas = await procesarRespuesta(response);
        if (jornadasAsignadas.length === 0) {
            mostrarEstado("lead.noAssignments", "secondary");
            return;
        }

        const selector = document.getElementById("selector-jornada");
        jornadasAsignadas.forEach((jornada) => {
            const opcion = document.createElement("option");
            opcion.value = jornada.id;
            opcion.textContent = `${jornada.nombre_institucion} - ${formatearFecha(jornada.fecha_hora)}`;
            selector.appendChild(opcion);
        });
        document.getElementById("panel-pasillero").hidden = false;
        document.getElementById("estado-pasillero").hidden = true;
        await cargarControlJornada();
    } catch (error) {
        console.error("No se pudieron cargar las jornadas asignadas:", error);
        mostrarEstado(error.message || "lead.loadError", "danger");
    }
}

async function cargarControlJornada() {
    const jornadaId = document.getElementById("selector-jornada").value;
    if (!jornadaId) return;

    try {
        const response = await fetch(`${API_JORNADAS_PASILLO_URL}/${jornadaId}/control`, {
            headers: obtenerHeadersJson(),
        });
        jornadaActual = await procesarRespuesta(response);
        renderizarJornada();
    } catch (error) {
        console.error("No se pudo cargar el control de la jornada:", error);
        mostrarEstado(error.message || "lead.loadError", "danger");
    }
}

function formatearFecha(fecha) {
    const language = I18n.getLanguage();
    const locale = language === "es" ? "es-ES" : "en-US";
    return new Intl.DateTimeFormat(locale, { dateStyle: "long", timeStyle: "short" })
        .format(new Date(fecha));
}

function renderizarJornada() {
    if (!jornadaActual) return;
    document.getElementById("institucion-jornada").textContent = jornadaActual.nombre_institucion;
    document.getElementById("fecha-jornada").textContent =
        `${t("lead.date")}: ${formatearFecha(jornadaActual.fecha_hora)}`;

    const tabla = document.getElementById("tabla-confirmados");
    tabla.replaceChildren();
    jornadaActual.voluntarios_confirmados.forEach((voluntario) => {
        const fila = document.createElement("tr");
        [
            `${voluntario.nombre} ${voluntario.apellido}`,
            voluntario.cedula,
            voluntario.stage_name || t("lead.notProvided"),
        ].forEach((valor) => {
            const celda = document.createElement("td");
            celda.textContent = valor;
            fila.appendChild(celda);
        });
        fila.dataset.voluntarioId = voluntario.voluntario_id;
        const crearCasillaAsistencia = (asistio) => {
            const celda = document.createElement("td");
            celda.className = "text-center align-middle";
            const checkbox = document.createElement("input");
            checkbox.type = "checkbox";
            checkbox.className = "form-check-input m-0";
            checkbox.dataset.asistencia = asistio ? "asistio" : "no-asistio";
            checkbox.dataset.asistio = String(asistio);
            checkbox.checked = voluntario.asistencia_reportada === asistio;
            checkbox.disabled = !["programada", "pospuesta"].includes(jornadaActual.estado);
            checkbox.setAttribute(
                "aria-label",
                `${voluntario.nombre} ${voluntario.apellido}: ${
                    t(asistio ? "lead.attended" : "lead.notAttended")
                }`,
            );
            celda.appendChild(checkbox);
            fila.appendChild(celda);
            return checkbox;
        };
        const casillaAsistio = crearCasillaAsistencia(true);
        const casillaNoAsistio = crearCasillaAsistencia(false);
        const casillasAsistencia = [casillaAsistio, casillaNoAsistio];
        casillasAsistencia.forEach((checkbox, index) => {
            checkbox.addEventListener("change", () => {
                if (checkbox.checked) {
                    casillasAsistencia[1 - index].checked = false;
                }
            });
        });
        tabla.appendChild(fila);
    });
    document.getElementById("sin-confirmados").hidden =
        jornadaActual.voluntarios_confirmados.length > 0;

    CAMPOS_INFORME.forEach((campo) => {
        const input = document.querySelector(`[name="${campo}"]`);
        input.value = jornadaActual[campo] ?? (input.type === "number" ? 0 : "");
    });

    const editable = ["programada", "pospuesta"].includes(jornadaActual.estado);
    document.querySelectorAll("#form-informe input, #form-informe textarea")
        .forEach((control) => { control.disabled = !editable; });
    document.getElementById("btn-guardar-informe").disabled = !editable;
    document.getElementById("estado-guardado").textContent = editable
        ? ""
        : t("lead.reportReadOnly");
}

async function guardarInforme(event) {
    event.preventDefault();
    if (!jornadaActual) return;
    if (!window.confirm(t("lead.saveConfirm"))) return;

    const boton = document.getElementById("btn-guardar-informe");
    boton.disabled = true;
    document.getElementById("estado-guardado").textContent = t("lead.saving");
    const informe = {};
    CAMPOS_INFORME.forEach((campo) => {
        const input = document.querySelector(`[name="${campo}"]`);
        informe[campo] = input.type === "number" ? Number(input.value) : input.value.trim() || null;
    });
    informe.asistencia_voluntarios = Array.from(
        document.querySelectorAll("#tabla-confirmados tr"),
        (fila) => {
            const seleccionada = fila.querySelector("input[type='checkbox']:checked");
            return {
                voluntario_id: Number(fila.dataset.voluntarioId),
                asistio: seleccionada ? seleccionada.dataset.asistio === "true" : null,
            };
        },
    );

    try {
        const response = await fetch(`${API_JORNADAS_PASILLO_URL}/${jornadaActual.id}/informe`, {
            method: "PATCH",
            headers: obtenerHeadersJson(),
            body: JSON.stringify(informe),
        });
        jornadaActual = await procesarRespuesta(response);
        renderizarJornada();
        document.getElementById("estado-guardado").textContent = t("lead.saveSuccess");
        window.alert(t("lead.saveSuccess"));
        window.location.href = "convocatorias.html#perfil-voluntario";
    } catch (error) {
        console.error("No se pudo guardar el informe:", error);
        document.getElementById("estado-guardado").textContent =
            error.message || t("lead.saveError");
    } finally {
        document.getElementById("btn-guardar-informe").disabled =
            !["programada", "pospuesta"].includes(jornadaActual?.estado);
    }
}

async function exportarInforme(formato) {
    if (!jornadaActual) return;
    try {
        const response = await fetch(
            `${API_REPORTES_PASILLO_URL}/${formato}?jornada_id=${jornadaActual.id}`,
            {
                headers: {
                    Authorization: `Bearer ${localStorage.getItem("token")}`,
                    "ngrok-skip-browser-warning": "69420",
                    "Content-Type": "application/json",
                },
            }
        );
        if (!response.ok) {
            await procesarRespuesta(response);
        }
        const archivo = await response.blob();
        const url = URL.createObjectURL(archivo);
        const enlace = document.createElement("a");
        enlace.href = url;
        enlace.download = `reporte_jornada_${jornadaActual.id}.${formato === "excel" ? "xlsx" : "pdf"}`;
        document.body.appendChild(enlace);
        enlace.click();
        enlace.remove();
        URL.revokeObjectURL(url);
    } catch (error) {
        console.error(`No se pudo exportar el informe ${formato}:`, error);
        window.alert(error.message || t("lead.exportError"));
    }
}
