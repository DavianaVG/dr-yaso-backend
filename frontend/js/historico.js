const API_JORNADAS_URL = "/api/jornadas/";
const API_JORNADA_HISTORICA_URL = "/api/jornadas/historico";
const API_PASILLEROS_URL = "/api/jornadas/pasilleros-disponibles";
const API_IMPORTAR_JORNADAS_URL = `${API_JORNADAS_URL}historico/importar`;
const API_INSTITUCIONES_URL = "/api/instituciones/";
const API_REPORTES_URL = "/api/reportes/jornadas";
const institucionesPorId = new Map();
const pasillerosPorId = new Map();
const DEBOUNCE_BUSQUEDA_MS = 250;
let institucionesDisponibles = [];
let pasillerosDisponibles = [];
let jornadasRegistradas = [];
let temporizadorBusqueda = null;
let jornadaSeleccionada = null;
let graficoInstituciones = null;

async function inicializarHistorico() {
    const token = typeof verificarSesion === "function"
        ? verificarSesion()
        : localStorage.getItem("token");
    if (!token || localStorage.getItem("role") !== "coordinador_general") {
        redirigirAlLogin();
        return;
    }

    // Inicializar vistas, selectores y formularios
    await Promise.all([
        cargarCatalogoInstituciones(),
        cargarPasillerosDisponibles(),
    ]);
    await cargarListadoJornadas();

    const formNuevaJornada = document.getElementById("form-nueva-jornada")
        || document.getElementById("form-crear-jornada-visitas");
    if (formNuevaJornada) {
        formNuevaJornada.addEventListener("submit", crearJornadaManual);
    }

    const formImportarExcel = document.getElementById("form-importar-excel")
        || document.getElementById("form-importar-excel-visitas");
    if (formImportarExcel) {
        formImportarExcel.addEventListener("submit", importarJornadasExcel);
    }
    document.getElementById("selectAnio")?.addEventListener(
        "change",
        renderizarJornadas,
    );
    document.getElementById("filtro-institucion-estadisticas")?.addEventListener(
        "change",
        renderizarEstadisticas,
    );
    document.getElementById("estadisticas-tab")?.addEventListener(
        "shown.bs.tab",
        renderizarEstadisticas,
    );
    document.getElementById("buscar-jornada")?.addEventListener("input", () => {
        window.clearTimeout(temporizadorBusqueda);
        temporizadorBusqueda = window.setTimeout(
            renderizarJornadas,
            DEBOUNCE_BUSQUEDA_MS,
        );
    });
    document.getElementById("btn-exportar-excel")?.addEventListener(
        "click",
        () => exportarReporte("excel"),
    );
    document.getElementById("btn-exportar-pdf")?.addEventListener(
        "click",
        () => exportarReporte("pdf"),
    );
    document.getElementById("btn-detalle-excel")?.addEventListener(
        "click",
        () => jornadaSeleccionada && exportarReporte("excel", jornadaSeleccionada.id),
    );
    document.getElementById("btn-detalle-pdf")?.addEventListener(
        "click",
        () => jornadaSeleccionada && exportarReporte("pdf", jornadaSeleccionada.id),
    );
    document.addEventListener("dr-yaso-language-change", () => {
        llenarFiltrosJornada();
        llenarSelectoresCatalogo();
        llenarFiltroInstitucionEstadisticas();
        renderizarJornadas();
        renderizarEstadisticas();
    });
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", inicializarHistorico, { once: true });
} else {
    inicializarHistorico();
}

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
            redirigirAlLogin();
        }
        throw new Error(data.detail || `Error HTTP (${response.status})`);
    }
    return data;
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

async function cargarCatalogoInstituciones() {
    try {
        const response = await fetch(API_INSTITUCIONES_URL, { headers: obtenerHeadersJson() });
        institucionesDisponibles = await procesarRespuesta(response);
        institucionesPorId.clear();
        institucionesDisponibles.forEach(inst => {
            institucionesPorId.set(inst.id, inst.nombre_lugar);
        });
        llenarSelectoresCatalogo();
    } catch (error) {
        console.error("Error al cargar instituciones:", error);
    }
}

async function cargarPasillerosDisponibles() {
    try {
        const response = await fetch(API_PASILLEROS_URL, { headers: obtenerHeadersJson() });
        pasillerosDisponibles = await procesarRespuesta(response);
        pasillerosPorId.clear();
        pasillerosDisponibles.forEach(pasillero => {
            pasillerosPorId.set(`${pasillero.tipo}:${pasillero.id}`, {
                nombre: `${pasillero.nombre} ${pasillero.apellido}`.trim(),
                alias: pasillero.stage_name || "",
            });
        });
        llenarSelectoresCatalogo();
    } catch (error) {
        console.error("Error al cargar pasilleros:", error);
    }
}

function llenarSelectoresCatalogo() {
    const selectInstitucion = document.getElementById("select-institucion")
        || document.getElementById("crear-jornada-institucion");
    if (selectInstitucion) {
        const selected = selectInstitucion.value;
        selectInstitucion.replaceChildren();
        const optionInicial = document.createElement("option");
        optionInicial.value = "";
        optionInicial.textContent = t("journeys.selectInstitution");
        selectInstitucion.appendChild(optionInicial);
        institucionesDisponibles.forEach(institucion => {
            const option = document.createElement("option");
            option.value = institucion.id;
            option.textContent = institucion.nombre_lugar;
            selectInstitucion.appendChild(option);
        });
        selectInstitucion.value = selected;
    }

    const selectPasillero = document.getElementById("select-pasillero")
        || document.getElementById("crear-jornada-pasillero");
    if (selectPasillero) {
        const selected = selectPasillero.value;
        selectPasillero.replaceChildren();
        const optionInicial = document.createElement("option");
        optionInicial.value = "";
        optionInicial.textContent = t("journeys.selectPasillero");
        selectPasillero.appendChild(optionInicial);
        pasillerosDisponibles.forEach(pasillero => {
            const option = document.createElement("option");
            option.value = `${pasillero.tipo}:${pasillero.id}`;
            option.textContent = `${pasillero.nombre} ${pasillero.apellido}`
                + (pasillero.stage_name ? ` (${pasillero.stage_name})` : "")
                + (pasillero.tipo === "coordinador_general"
                    ? ` (${t("historico.coordinatorRole")})`
                    : "");
            selectPasillero.appendChild(option);
        });
        selectPasillero.value = selected;
    }
}

async function cargarListadoJornadas() {
    try {
        const response = await fetch(API_JORNADAS_URL, { headers: obtenerHeadersJson() });
        jornadasRegistradas = await procesarRespuesta(response);
        llenarFiltrosJornada();
        llenarFiltroInstitucionEstadisticas();
        renderizarJornadas();
        renderizarEstadisticas();
    } catch (error) {
        console.error("Error al cargar jornadas:", error);
        const tbody = document.getElementById("tabla-jornadas-registradas")
            || document.getElementById("tabla-jornadas");
        if (tbody) {
            const fila = document.createElement("tr");
            const celda = document.createElement("td");
            celda.colSpan = 6;
            celda.className = "text-center text-danger py-4";
            celda.textContent = `${t("msg_error_cargar")} ${error.message}`;
            fila.appendChild(celda);
            tbody.replaceChildren(fila);
        }
    }
}

function llenarFiltrosJornada() {
    const selectAnio = document.getElementById("selectAnio");
    if (!selectAnio) return;

    const anioActual = new Date().getFullYear();
    const valorAnioSeleccionado = selectAnio.value;
    const anioSeleccionado = Number(valorAnioSeleccionado);
    const anios = [...new Set(jornadasRegistradas
        .map((jornada) => new Date(jornada.fecha_hora).getFullYear())
        .filter(Number.isFinite))]
        .sort((a, b) => b - a);
    if (anios.length === 0) anios.push(anioActual);

    selectAnio.replaceChildren();
    const optionTodos = document.createElement("option");
    optionTodos.value = "";
    optionTodos.textContent = t("historico.allYears");
    selectAnio.appendChild(optionTodos);
    anios.forEach((anio) => {
        const option = document.createElement("option");
        option.value = anio;
        option.textContent = anio;
        selectAnio.appendChild(option);
    });
    if (valorAnioSeleccionado === "") {
        selectAnio.value = "";
    } else if (anios.includes(anioSeleccionado)) {
        selectAnio.value = String(anioSeleccionado);
    } else {
        selectAnio.value = String(anios[0]);
    }

    window.I18n?.apply();
}

function obtenerJornadasFiltradas() {
    const selectAnio = document.getElementById("selectAnio");
    const busqueda = normalizarTexto(
        document.getElementById("buscar-jornada")?.value || "",
    );
    const anio = Number(selectAnio?.value);
    return jornadasRegistradas.filter((jornada) => {
        if (anio && new Date(jornada.fecha_hora).getFullYear() !== anio) return false;
        if (!busqueda) return true;

        const fecha = new Date(jornada.fecha_hora);
        const fechaValida = !Number.isNaN(fecha.getTime());
        const fechaISO = !fechaValida
            ? ""
            : `${fecha.getFullYear()}-${String(fecha.getMonth() + 1).padStart(2, "0")}-${String(fecha.getDate()).padStart(2, "0")}`;
        const fechaLocal = !fechaValida
            ? ""
            : fecha.toLocaleDateString(I18n.getLanguage() === "es" ? "es-ES" : "en-US");
        const institucion = jornada.nombre_institucion
            || institucionesPorId.get(jornada.lugar_id)
            || "";
        const datosPasillero = obtenerPasilleroJornada(jornada);
        const pasillero = jornada.pasillero_nombre
            ? `${jornada.pasillero_nombre} ${jornada.pasillero_apellido || ""}`
            : datosPasillero?.nombre || "";
        const buscarId = /^\d+$/.test(busqueda)
            && String(jornada.id) === busqueda;
        const buscarFecha = normalizarTexto(`${fechaISO} ${fechaLocal}`)
            .includes(busqueda);
        const buscarTexto = normalizarTexto(`${institucion} ${pasillero}`)
            .includes(busqueda);
        return buscarId || buscarFecha || buscarTexto;
    });
}

function normalizarTexto(texto) {
    return texto
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLocaleLowerCase()
        .trim();
}

function obtenerPasilleroJornada(jornada) {
    const tipo = jornada.Pasillero_coordinador_id
        ? "coordinador_general"
        : "voluntario";
    const id = jornada.Pasillero_coordinador_id || jornada.Pasillero_id;
    return pasillerosPorId.get(`${tipo}:${id}`);
}

function renderizarJornadas() {
    const jornadas = obtenerJornadasFiltradas();
    const tbody = document.getElementById("tabla-jornadas-registradas")
        || document.getElementById("tabla-jornadas");
    const contador = document.getElementById("contador-jornadas");
    const contadorAnterior = document.getElementById("total-jornadas");
    if (!tbody) return;

    tbody.innerHTML = "";
    const textoContador = `${jornadas.length} ${t("visits.count")}`;
    if (contador) contador.textContent = textoContador;
    if (contadorAnterior) contadorAnterior.textContent = textoContador;

    if (jornadas.length === 0) {
        const fila = document.createElement("tr");
        const celda = document.createElement("td");
        celda.colSpan = 6;
        celda.className = "text-center text-muted py-4";
        celda.textContent = t("msg_sin_jornadas");
        fila.appendChild(celda);
        tbody.appendChild(fila);
        return;
    }

    jornadas.forEach(j => {
        const tr = document.createElement("tr");
        const id = document.createElement("td");
        id.textContent = j.id;
        const fecha = document.createElement("td");
        fecha.textContent = new Date(j.fecha_hora).toLocaleString();
        const institucion = document.createElement("td");
        institucion.className = "fw-bold";
        institucion.textContent = j.nombre_institucion
            || institucionesPorId.get(j.lugar_id)
            || "N/A";
        const pasillero = document.createElement("td");
        const datosPasillero = obtenerPasilleroJornada(j);
        const nombrePasillero = j.pasillero_nombre
            ? `${j.pasillero_nombre} ${j.pasillero_apellido || ""}`.trim()
            : datosPasillero?.nombre;
        pasillero.textContent = nombrePasillero
            ? `${nombrePasillero}${j.pasillero_alias || datosPasillero?.alias
                ? ` (${j.pasillero_alias || datosPasillero.alias})`
                : ""}`
            : t("msg_jornada_sin_asignar");
        const estado = document.createElement("td");
        const badge = document.createElement("span");
        badge.className = "badge bg-info text-dark";
        badge.textContent = j.estado === "realizada"
            ? t("journeys.completed")
            : j.estado;
        estado.appendChild(badge);
        const acciones = document.createElement("td");
        acciones.className = "text-end";
        const botonEliminar = document.createElement("button");
        botonEliminar.className = "btn btn-sm btn-outline-danger";
        botonEliminar.type = "button";
        botonEliminar.setAttribute(
            "aria-label",
            t("journeys.deleteLabel", { id: j.id }),
        );
        botonEliminar.innerHTML = '<i class="bi bi-trash"></i>';
        botonEliminar.addEventListener("click", (event) => {
            event.stopPropagation();
            eliminarJornada(j.id);
        });
        acciones.appendChild(botonEliminar);
        tr.append(id, fecha, institucion, pasillero, estado, acciones);
        tr.className = "table-row-clickable";
        tr.tabIndex = 0;
        tr.setAttribute("role", "button");
        tr.setAttribute("aria-label", t("historico.openDetails", { id: j.id }));
        tr.addEventListener("click", () => mostrarDetalleJornada(j));
        tr.addEventListener("keydown", (event) => {
            if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                mostrarDetalleJornada(j);
            }
        });
        tbody.appendChild(tr);
    });
}

function llenarFiltroInstitucionEstadisticas() {
    const filtro = document.getElementById("filtro-institucion-estadisticas");
    if (!filtro) return;

    const seleccionada = filtro.value;
    const instituciones = new Map();
    jornadasRegistradas.forEach((jornada) => {
        const nombre = obtenerNombreInstitucionJornada(jornada);
        const valor = jornada.lugar_id === null || jornada.lugar_id === undefined
            ? `nombre:${normalizarTexto(nombre)}`
            : String(jornada.lugar_id);
        instituciones.set(valor, nombre);
    });

    filtro.replaceChildren();
    const todas = document.createElement("option");
    todas.value = "";
    todas.textContent = t("historico.allInstitutions");
    filtro.appendChild(todas);
    [...instituciones.entries()]
        .sort(([, nombreA], [, nombreB]) => nombreA.localeCompare(nombreB))
        .forEach(([valor, nombre]) => {
            const opcion = document.createElement("option");
            opcion.value = valor;
            opcion.textContent = nombre;
            filtro.appendChild(opcion);
        });
    filtro.value = instituciones.has(seleccionada) ? seleccionada : "";
}

function obtenerJornadasEstadisticasFiltradas() {
    const institucionSeleccionada = document.getElementById(
        "filtro-institucion-estadisticas",
    )?.value;
    if (!institucionSeleccionada) return jornadasRegistradas;

    return jornadasRegistradas.filter((jornada) => {
        const valor = jornada.lugar_id === null || jornada.lugar_id === undefined
            ? `nombre:${normalizarTexto(obtenerNombreInstitucionJornada(jornada))}`
            : String(jornada.lugar_id);
        return valor === institucionSeleccionada;
    });
}

function obtenerNombreInstitucionJornada(jornada) {
    return jornada.nombre_institucion
        || institucionesPorId.get(jornada.lugar_id)
        || t("historico.unknownInstitution");
}

function renderizarEstadisticas() {
    const jornadas = obtenerJornadasEstadisticasFiltradas();
    actualizarEstadisticas(jornadas);
    actualizarGraficoInstituciones(jornadas);
}

function mostrarDetalleJornada(jornada) {
    jornadaSeleccionada = jornada;
    const contenido = document.getElementById("detalle-jornada-contenido");
    const modal = document.getElementById("modalDetalleJornada");
    if (!contenido || !modal) return;

    const institucion = jornada.nombre_institucion
        || institucionesPorId.get(jornada.lugar_id)
        || "N/A";
    const pasillero = jornada.pasillero_nombre
        ? `${jornada.pasillero_nombre} ${jornada.pasillero_apellido || ""}`.trim()
        : obtenerPasilleroJornada(jornada)?.nombre || t("msg_jornada_sin_asignar");
    const asistentes = (jornada.asistentes_historicos || [])
        .map((asistente) => `${asistente.nombre} ${asistente.apellido}`.trim());
    const filas = [
        ["historico.detailId", jornada.id],
        ["historico.detailDate", new Date(jornada.fecha_hora).toLocaleString()],
        ["historico.detailInstitution", institucion],
        ["historico.detailPasillero", pasillero],
        ["historico.detailStatus", jornada.estado === "realizada"
            ? t("journeys.completed")
            : jornada.estado],
        ["historico.children", jornada.pacientes_ninos ?? 0],
        ["historico.adults", jornada.pacientes_adultos ?? 0],
        ["historico.childrenCompanions", jornada.acompanantes_ninos ?? 0],
        ["historico.adultCompanions", jornada.acompanantes_adultos ?? 0],
        ["historico.companionsTotal", jornada.acompanantes ?? 0],
        ["historico.medical", jornada.personal_medico ?? 0],
        ["historico.nursing", jornada.personal_enfermeria ?? 0],
        ["historico.cleaning", jornada.personal_limpieza ?? 0],
        ["historico.security", jornada.personal_seguridad ?? 0],
        ["historico.support", jornada.personal_apoyo ?? 0],
        ["historico.floors", jornada.pisos_visitados ?? t("historico.notRecorded")],
        ["historico.emergency", jornada.emergencia_registrada || t("historico.notRecorded")],
        ["historico.attendees", asistentes.length
            ? asistentes.join(", ")
            : t("historico.notRecorded")],
        ["historico.visitObservations", jornada.observaciones || t("historico.notRecorded")],
        ["historico.transcriptionObservations", jornada.observaciones_volcada || t("historico.notRecorded")],
    ];
    contenido.replaceChildren();
    filas.forEach(([etiqueta, valor]) => {
        const titulo = document.createElement("dt");
        titulo.className = "col-sm-4";
        titulo.textContent = t(etiqueta);
        const dato = document.createElement("dd");
        dato.className = "col-sm-8";
        dato.textContent = valor;
        contenido.append(titulo, dato);
    });
    window.I18n?.apply(modal);
    bootstrap.Modal.getOrCreateInstance(modal).show();
}

function actualizarEstadisticas(jornadas) {
    const pacientesNinos = jornadas.reduce(
        (total, jornada) => total + (Number(jornada.pacientes_ninos) || 0),
        0,
    );
    const pacientesAdultos = jornadas.reduce(
        (total, jornada) => total + (Number(jornada.pacientes_adultos) || 0),
        0,
    );

    const estadisticas = {
        "stat-jornadas": jornadas.length,
        "stat-pacientes-ninos": pacientesNinos,
        "stat-pacientes-adultos": pacientesAdultos,
        "stat-total-visitas": jornadas.filter(
            (jornada) => ["realizada", "completada"].includes(
                String(jornada.estado).toLocaleLowerCase(),
            ),
        ).length,
    };
    Object.entries(estadisticas).forEach(([id, valor]) => {
        const elemento = document.getElementById(id);
        if (elemento) elemento.textContent = valor.toLocaleString();
    });
    actualizarRankingInstituciones(jornadas);
}

function actualizarRankingInstituciones(jornadas) {
    const ranking = document.getElementById("ranking-instituciones");
    if (!ranking) return;

    const instituciones = obtenerResumenInstituciones(jornadas).slice(0, 5);
    ranking.replaceChildren();

    if (instituciones.length === 0) {
        const vacio = document.createElement("li");
        vacio.className = "text-muted";
        vacio.textContent = t("historico.impactRankingEmpty");
        ranking.appendChild(vacio);
        return;
    }

    const maxPacientes = Math.max(...instituciones.map((institucion) => institucion.pacientes), 1);
    instituciones.forEach((institucion) => {
        const item = document.createElement("li");
        item.className = "mb-3";

        const encabezado = document.createElement("div");
        encabezado.className = "d-flex justify-content-between gap-3 mb-1";
        const nombre = document.createElement("span");
        nombre.className = "fw-semibold text-truncate";
        nombre.textContent = institucion.nombre;
        const resumen = document.createElement("span");
        resumen.className = "text-muted small text-nowrap";
        resumen.textContent = t("historico.impactRankingValues", {
            patients: institucion.pacientes.toLocaleString(),
            visits: institucion.jornadas.toLocaleString(),
        });
        encabezado.append(nombre, resumen);

        const progreso = document.createElement("div");
        progreso.className = "progress";
        progreso.setAttribute("role", "progressbar");
        progreso.setAttribute("aria-label", t("historico.impactRankingProgress", {
            institution: institucion.nombre,
        }));
        progreso.setAttribute("aria-valuemin", "0");
        progreso.setAttribute("aria-valuemax", String(maxPacientes));
        progreso.setAttribute("aria-valuenow", String(institucion.pacientes));
        const barra = document.createElement("div");
        barra.className = "progress-bar bg-danger";
        barra.style.width = `${(institucion.pacientes / maxPacientes) * 100}%`;
        barra.setAttribute("aria-hidden", "true");
        progreso.appendChild(barra);
        item.append(encabezado, progreso);
        ranking.appendChild(item);
    });
}

function obtenerResumenInstituciones(jornadas) {
    const porInstitucion = new Map();
    jornadas.forEach((jornada) => {
        const institucionId = jornada.lugar_id;
        const nombre = obtenerNombreInstitucionJornada(jornada);
        const resumen = porInstitucion.get(institucionId) || {
            nombre,
            jornadas: 0,
            pacientesNinos: 0,
            pacientesAdultos: 0,
        };
        resumen.jornadas += 1;
        resumen.pacientesNinos += Number(jornada.pacientes_ninos) || 0;
        resumen.pacientesAdultos += Number(jornada.pacientes_adultos) || 0;
        porInstitucion.set(institucionId, resumen);
    });

    return [...porInstitucion.values()]
        .map((institucion) => ({
            ...institucion,
            pacientes: institucion.pacientesNinos + institucion.pacientesAdultos,
        }))
        .sort((a, b) => (
            b.pacientes - a.pacientes
            || b.jornadas - a.jornadas
            || a.nombre.localeCompare(b.nombre)
        ));
}

function actualizarGraficoInstituciones(jornadas) {
    const canvas = document.getElementById("grafico-instituciones");
    if (!canvas || typeof Chart === "undefined") return;

    const instituciones = obtenerResumenInstituciones(jornadas).slice(0, 10);
    const datos = {
        labels: instituciones.map((institucion) => institucion.nombre),
        datasets: [{
            label: t("historico.impactChartDataset"),
            data: instituciones.map((institucion) => institucion.pacientes),
            backgroundColor: "rgba(220, 53, 69, 0.75)",
            borderColor: "#dc3545",
            borderWidth: 1,
        }],
    };
    const opciones = {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: { display: false },
            tooltip: {
                callbacks: {
                    label: (context) => t("historico.impactChartTooltip", {
                        patients: context.parsed.x.toLocaleString(),
                    }),
                },
            },
        },
        scales: {
            x: {
                beginAtZero: true,
                ticks: { precision: 0 },
                title: {
                    display: true,
                    text: t("historico.impactChartAxis"),
                },
            },
        },
    };

    if (graficoInstituciones) {
        graficoInstituciones.data = datos;
        graficoInstituciones.options = opciones;
        graficoInstituciones.update();
        return;
    }

    graficoInstituciones = new Chart(canvas, {
        type: "bar",
        data: datos,
        options: opciones,
    });
}

async function crearJornadaManual(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const institucionId = document.getElementById("select-institucion")
        || document.getElementById("crear-jornada-institucion");
    const fechaHora = document.getElementById("input-fecha-hora")
        || document.getElementById("crear-jornada-fecha");
    const pasilleroId = document.getElementById("select-pasillero")
        || document.getElementById("crear-jornada-pasillero");
    const asistentesInput = document.getElementById("input-asistentes");
    if (!institucionId || !fechaHora || !pasilleroId || !asistentesInput) {
        window.alert(t("journeys.formError"));
        return;
    }
    if (!form.reportValidity()) return;

    let asistentes;
    try {
        asistentes = asistentesInput.value
            .split(/\r?\n/)
            .map((linea) => linea.trim())
            .filter(Boolean)
            .map((nombreCompleto) => {
                const partes = nombreCompleto.split(/\s+/);
                if (partes.length < 2) {
                    throw new Error(t("historico.attendeeNameError"));
                }
                return {
                    nombre: partes.slice(0, -1).join(" "),
                    apellido: partes[partes.length - 1],
                };
            });
    } catch (error) {
        window.alert(error.message);
        return;
    }
    const [tipoPasillero, idPasillero] = pasilleroId.value.split(":");
    const valor = (id) => Number(document.getElementById(id).value || 0);
    const payload = {
        lugar_id: Number(institucionId.value),
        fecha_hora: new Date(fechaHora.value).toISOString(),
        Pasillero_id: tipoPasillero === "voluntario" ? Number(idPasillero) : null,
        Pasillero_coordinador_id: tipoPasillero === "coordinador_general"
            ? Number(idPasillero)
            : null,
        asistentes,
        pacientes_ninos: valor("input-pacientes-ninos"),
        pacientes_adultos: valor("input-pacientes-adultos"),
        acompanantes_ninos: valor("input-acompanantes-ninos"),
        acompanantes_adultos: valor("input-acompanantes-adultos"),
        personal_medico: valor("input-personal-medico"),
        personal_enfermeria: valor("input-personal-enfermeria"),
        personal_limpieza: valor("input-personal-limpieza"),
        personal_seguridad: valor("input-personal-seguridad"),
        personal_apoyo: valor("input-personal-apoyo"),
        pisos_visitados: document.getElementById("input-pisos-visitados").value
            ? valor("input-pisos-visitados")
            : null,
        emergencia_registrada: document.getElementById("input-emergencia").value.trim() || null,
        observaciones: document.getElementById("input-observaciones").value.trim() || null,
        observaciones_volcada:
            document.getElementById("input-observaciones-volcada").value.trim() || null,
    };

    try {
        const response = await fetch(API_JORNADA_HISTORICA_URL, {
            method: "POST",
            headers: obtenerHeadersJson(),
            body: JSON.stringify(payload)
        });
        const jornadaCreada = await procesarRespuesta(response);

        // Cerrar modal y refrescar
        const modalEl = document.getElementById("modalNuevaJornada")
            || document.getElementById("modal-crear-jornada");
        if (modalEl) bootstrap.Modal.getOrCreateInstance(modalEl).hide();
        form.reset();
        await cargarListadoJornadas();
        const selectAnio = document.getElementById("selectAnio");
        const anioJornada = new Date(jornadaCreada.fecha_hora).getFullYear();
        if (selectAnio && Number.isFinite(anioJornada)) {
            selectAnio.value = String(anioJornada);
            renderizarJornadas();
        }
    } catch (error) {
        window.alert(`No se pudo crear la jornada: ${error.message}`);
    }
}

async function importarJornadasExcel(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const fileInput = document.getElementById("input-archivo-excel")
        || document.getElementById("archivo-excel-visitas");
    if (!fileInput?.files[0]) return;

    const formData = new FormData();
    formData.append("archivo", fileInput.files[0]);

    try {
        const response = await fetch(API_IMPORTAR_JORNADAS_URL, {
            method: "POST",
            headers: {
                Authorization: `Bearer ${localStorage.getItem("token")}`,
                "ngrok-skip-browser-warning": "69420"
            },
            body: formData
        });
        const resultado = await procesarRespuesta(response);

        const mensaje = `${resultado.importadas} jornada(s) importada(s).`
            + (resultado.errores.length
                ? `\n${resultado.errores.length} fila(s) no pudieron importarse.`
                : "");
        window.alert(mensaje);
        const modalEl = document.getElementById("modalImportarExcel")
            || document.getElementById("modal-importar-excel");
        if (modalEl) bootstrap.Modal.getOrCreateInstance(modalEl).hide();
        form.reset();
        await cargarListadoJornadas();
    } catch (error) {
        window.alert(`No se pudo importar el archivo: ${error.message}`);
    }
}

async function eliminarJornada(id) {
    if (!window.confirm("¿Seguro que deseas eliminar esta jornada registrada?")) return;
    try {
        const response = await fetch(`${API_JORNADAS_URL}${id}`, {
            method: "DELETE",
            headers: obtenerHeadersJson()
        });
        await procesarRespuesta(response);
        await cargarListadoJornadas();
    } catch (error) {
        window.alert(`No se pudo eliminar la jornada: ${error.message}`);
    }
}

async function fetchReporteAutenticado(url, opciones = {}) {
    return fetch(url, {
        ...opciones,
        headers: obtenerHeadersJson(),
    });
}

async function exportarReporte(formato, jornadaId = null) {
    const anio = document.getElementById("selectAnio")?.value;
    if (!jornadaId && !anio) {
        window.alert(t("visits.selectYear"));
        return;
    }

    const parametros = new URLSearchParams(
        jornadaId ? { jornada_id: jornadaId } : { year: anio },
    );
    try {
        const response = await fetchReporteAutenticado(`${API_REPORTES_URL}/${formato}?${parametros}`, {
            headers: {
                Authorization: `******"token")}`,
                "ngrok-skip-browser-warning": "69420",
            },
        });
        if (!response.ok) {
            await procesarRespuesta(response);
        }
        const archivo = await response.blob();
        const enlace = document.createElement("a");
        enlace.href = URL.createObjectURL(archivo);
        enlace.download = obtenerNombreArchivo(
            response.headers.get("Content-Disposition"),
            jornadaId
                ? `reporte_jornada_${jornadaId}.${formato === "excel" ? "xlsx" : "pdf"}`
                : `reporte_jornadas_${anio}.${formato === "excel" ? "xlsx" : "pdf"}`,
        );
        document.body.appendChild(enlace);
        enlace.click();
        enlace.remove();
        window.setTimeout(() => URL.revokeObjectURL(enlace.href), 1000);
    } catch (error) {
        console.error("Error al exportar jornadas:", error);
        window.alert(`${t("msg_exportar_error")} ${error.message}`);
    }
}

function obtenerNombreArchivo(contentDisposition, nombrePredeterminado) {
    const coincidencia = contentDisposition?.match(/filename="?([^";]+)"?/i);
    return coincidencia?.[1] || nombrePredeterminado;
}