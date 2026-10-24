let jornadasCargadas = [];
let jornadasVisibles = [];
let jornadaDetalleActiva = null;
let idiomaActual = localStorage.getItem("dr-yaso-language") === "en" ? "en" : "es";

function obtenerHeadersApi(headers = {}) {
    return {
        ...headers,
        "ngrok-skip-browser-warning": "69420",
        "Content-Type": "application/json",
    };
}

const traducciones = {
    es: {
        titulo_documento: "Jornadas / Visitas - Doctor Yaso",
        marca_sede: "Doctor Yaso - Los Teques",
        alt_logo: "Logo Doctor Yaso",
        aria_menu: "Abrir menú",
        nav_inicio: "Inicio",
        nav_voluntarios: "Voluntarios",
        nav_jornadas: "Convocatorias",
        nav_visitas: "Visitas",
        tab_historial: "Visitas",
        tab_estadisticas: "Estadísticas",
        titulo_pagina: "Jornadas / Visitas",
        subtitulo_pagina: "Histórico operativo y generación de reportes",
        placeholder_buscar: "Buscar por institución, ID...",
        label_anio: "Seleccionar Año",
        label_jornada: "Jornada Específica (Opcional)",
        opcion_todas_jornadas: "Todas las jornadas del año (Reporte General)",
        btn_filtrar: "Filtrar",
        titulo_tabla: "Listado de Jornadas Registradas",
        th_id: "ID",
        th_fecha: "Fecha / Hora",
        th_lugar: "Lugar / Institución",
        th_pasillero: "Pasillero",
        th_estado: "Estado",
        th_acciones: "Acciones",
        borrar_jornada: "Eliminar jornada",
        confirmar_borrado_jornada: "¿Eliminar permanentemente la jornada #{id}? Se borrarán sus asistencias e informes; esta acción no se puede deshacer.",
        jornada_eliminada: "La jornada se eliminó correctamente.",
        error_borrar_jornada: "No se pudo eliminar la jornada.",
        cargando: "Cargando jornadas...",
        titulo_reporte: "¿Listo para descargar el reporte?",
        desc_reporte: "Se exportará el reporte consolidado de todas las jornadas del año 2026.",
        btn_excel: "Exportar Excel",
        btn_pdf: "Exportar PDF",
        error_exportacion: "No se pudo descargar el reporte",
        modal_titulo: "Detalle del Informe de Pasillero",
        modal_cerrar: "Cerrar",
        jornadas_encontradas: "jornada(s) encontrada(s)",
        sin_resultados: "No se encontraron jornadas registradas.",
        error_carga: "No se pudieron cargar las jornadas.",
        sin_institucion: "Sin institución",
        no_asignado: "No asignado",
        sin_fecha: "N/A",
        estado_programada: "Programada",
        estado_pospuesta: "Pospuesta",
        estado_cancelada: "Cancelada",
        estado_completada: "Completada",
        detalle_id: "ID Jornada",
        detalle_fecha: "Fecha y Hora",
        detalle_institucion: "Institución",
        detalle_pasillero: "Pasillero Responsable",
        detalle_asistencia: "Control de Voluntarios y Asistencia",
        detalle_voluntarios: "Voluntarios asistentes",
        detalle_pendiente: "Pendiente",
        detalle_metricas: "Métricas e Impacto",
        detalle_ninos: "Pacientes (niños)",
        detalle_adultos: "Pacientes (adultos)",
        detalle_acompanantes: "Acompañantes",
        detalle_personal_medico: "Personal médico",
        detalle_personal_apoyo: "Personal de apoyo",
        detalle_visita: "Detalles de la Visita",
        detalle_pisos: "Pisos visitados",
        detalle_emergencia: "Emergencia registrada",
        detalle_observaciones: "Observaciones",
        emergencia_no: "Ninguna",
        stats_title: "Estadísticas de impacto por institución",
        stats_filter: "Filtrar resumen por institución",
        stats_all: "Todas las instituciones",
        stats_visits: "Jornadas realizadas",
        stats_visitsShort: "Jornadas",
        stats_children: "Pacientes niños",
        stats_adults: "Pacientes adultos",
        stats_companions: "Acompañantes",
        stats_medical: "Personal médico",
        stats_support: "Personal de apoyo",
        stats_totalImpact: "Personas impactadas",
        stats_chart: "Personas impactadas por institución",
        stats_comparison: "Comparativo por institución",
        stats_institution: "Institución",
        stats_chartEmpty: "No hay jornadas completadas para comparar.",
        stats_loading: "Cargando estadísticas...",
        stats_error: "No se pudieron cargar las estadísticas.",
        stats_exportError: "No se pudo exportar las estadísticas."
    },
    en: {
        titulo_documento: "Visits / Field Days - Doctor Yaso",
        marca_sede: "Doctor Yaso - Los Teques",
        alt_logo: "Doctor Yaso logo",
        aria_menu: "Open menu",
        nav_inicio: "Home",
        nav_voluntarios: "Volunteers",
        nav_jornadas: "Calls",
        nav_visitas: "Visits",
        tab_historial: "Visits",
        tab_estadisticas: "Statistics",
        titulo_pagina: "Visits / Field Days",
        subtitulo_pagina: "Operational history and report generation",
        placeholder_buscar: "Search by institution, ID...",
        label_anio: "Select Year",
        label_jornada: "Specific Visit (Optional)",
        opcion_todas_jornadas: "All visits of the year (General Report)",
        btn_filtrar: "Filter",
        titulo_tabla: "Registered Visits List",
        th_id: "ID",
        th_fecha: "Date / Time",
        th_lugar: "Location / Institution",
        th_pasillero: "Coordinator",
        th_estado: "Status",
        th_acciones: "Actions",
        borrar_jornada: "Delete visit",
        confirmar_borrado_jornada: "Permanently delete visit #{id}? Its attendance records and reports will also be deleted; this cannot be undone.",
        jornada_eliminada: "The visit was deleted.",
        error_borrar_jornada: "Could not delete the visit.",
        cargando: "Loading visits...",
        titulo_reporte: "Ready to download the report?",
        desc_reporte: "The consolidated report for all visits in 2026 will be exported.",
        btn_excel: "Export Excel",
        btn_pdf: "Export PDF",
        error_exportacion: "The report could not be downloaded",
        modal_titulo: "Field Report Details",
        modal_cerrar: "Close",
        jornadas_encontradas: "visit(s) found",
        sin_resultados: "No registered visits found.",
        error_carga: "Failed to load visits.",
        sin_institucion: "No institution",
        no_asignado: "Unassigned",
        sin_fecha: "N/A",
        estado_programada: "Scheduled",
        estado_pospuesta: "Postponed",
        estado_cancelada: "Cancelled",
        estado_completada: "Completed",
        detalle_id: "Visit ID",
        detalle_fecha: "Date & Time",
        detalle_institucion: "Institution",
        detalle_pasillero: "Lead Coordinator",
        detalle_asistencia: "Volunteers & Attendance",
        detalle_voluntarios: "Attending volunteers",
        detalle_pendiente: "Pending",
        detalle_metricas: "Metrics & Impact",
        detalle_ninos: "Child Patients",
        detalle_adultos: "Adult Patients",
        detalle_acompanantes: "Companions",
        detalle_personal_medico: "Medical Staff",
        detalle_personal_apoyo: "Support Staff",
        detalle_visita: "Visit Details",
        detalle_pisos: "Floors visited",
        detalle_emergencia: "Emergency registered",
        detalle_observaciones: "Notes",
        emergencia_no: "None",
        stats_title: "Impact statistics by institution",
        stats_filter: "Filter summary by institution",
        stats_all: "All institutions",
        stats_visits: "Completed visits",
        stats_visitsShort: "Visits",
        stats_children: "Child patients",
        stats_adults: "Adult patients",
        stats_companions: "Companions",
        stats_medical: "Medical staff",
        stats_support: "Support staff",
        stats_totalImpact: "People impacted",
        stats_chart: "People impacted by institution",
        stats_comparison: "Institution comparison",
        stats_institution: "Institution",
        stats_chartEmpty: "There are no completed visits to compare.",
        stats_loading: "Loading statistics...",
        stats_error: "Could not load statistics.",
        stats_exportError: "Could not export statistics."
    }
};

document.addEventListener("DOMContentLoaded", () => {
    verificarSesion();
    aplicarTraducciones();
    cargarHistoricoJornadas();
    cargarEstadisticasInstituciones();

    document.getElementById("select-institucion-estadisticas")?.addEventListener(
        "change",
        () => cargarEstadisticasInstituciones()
    );

    // Evento de clic directo en el botón de idioma
    const btnLang = document.getElementById("btn-lang");
    if (btnLang) {
        btnLang.addEventListener("click", (e) => {
            e.preventDefault();
            idiomaActual = (idiomaActual === "es") ? "en" : "es";
            localStorage.setItem("dr-yaso-language", idiomaActual);
            aplicarTraducciones();
            renderizarTablaJornadas(jornadasVisibles);
            actualizarSelectJornadasEspecificas(jornadasCargadas);
            cargarEstadisticasInstituciones();
            if (jornadaDetalleActiva) {
                actualizarContenidoDetalle(jornadaDetalleActiva);
            }
        });
    }

    // Buscador en tiempo real con lupa
    const inputBuscar = document.getElementById("input-buscar-jornada");
    if (inputBuscar) {
        inputBuscar.addEventListener("input", (e) => {
            const texto = e.target.value.toLowerCase();
            const filtradas = jornadasCargadas.filter(j =>
                (j.nombre_lugar && j.nombre_lugar.toLowerCase().includes(texto)) ||
                (j.id && j.id.toString().includes(texto)) ||
                (j.pasillero && j.pasillero.toLowerCase().includes(texto))
            );
            renderizarTablaJornadas(filtradas);
        });
    }

    // Formulario de Filtro
    const formFiltro = document.getElementById("form-filtro-reporte");
    if (formFiltro) {
        formFiltro.addEventListener("submit", (e) => {
            e.preventDefault();
            const anio = document.getElementById("select-anio").value;
            const jornadaId = document.getElementById("select-jornada").value;
            cargarHistoricoJornadas(anio, jornadaId);
        });
    }

    // Exportaciones
    document.getElementById("btn-exportar-excel")?.addEventListener("click", () => exportarReporte("excel"));
    document.getElementById("btn-exportar-pdf")?.addEventListener("click", () => exportarReporte("pdf"));
    document.getElementById("btn-estadisticas-excel")?.addEventListener("click", () => descargarEstadisticas("excel"));
    document.getElementById("btn-estadisticas-pdf")?.addEventListener("click", () => descargarEstadisticas("pdf"));
    document.getElementById("btn-modal-exportar-excel")?.addEventListener("click", () => descargarReporteModal("excel"));
    document.getElementById("btn-modal-exportar-pdf")?.addEventListener("click", () => descargarReporteModal("pdf"));
});

async function cargarEstadisticasInstituciones() {
    const token = localStorage.getItem("token");
    const estado = document.getElementById("estado-estadisticas");
    const selector = document.getElementById("select-institucion-estadisticas");
    if (!token || !estado || !selector) return;

    estado.className = "col-12 small text-muted";
    estado.textContent = traducciones[idiomaActual].stats_loading;
    try {
        const url = new URL("/api/reportes/jornadas/estadisticas", window.location.origin);
        if (selector.value) url.searchParams.set("institucion_id", selector.value);
        const response = await fetch(url, {
            headers: obtenerHeadersApi({ Authorization: "Bearer " + token }),
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            if (response.status === 401 || response.status === 403) {
                throw new Error(response.status === 403
                    ? "Acceso denegado: se requieren permisos de Coordinador General."
                    : "La sesión expiró. Inicia sesión nuevamente.");
            }
            throw new Error(data.detail || `HTTP ${response.status}`);
        }

        actualizarSelectorInstituciones(data.instituciones, selector.value);
        renderizarEstadisticasInstituciones(data);
        estado.textContent = "";
    } catch (error) {
        console.error("No se pudieron cargar las estadísticas por institución:", error);
        estado.className = "col-12 small text-danger";
        estado.textContent = `${traducciones[idiomaActual].stats_error} ${error.message}`;
    }
}

async function descargarEstadisticas(formato) {
    const token = localStorage.getItem("token");
    const estado = document.getElementById("estado-estadisticas");
    const selector = document.getElementById("select-institucion-estadisticas");
    const boton = document.getElementById(`btn-estadisticas-${formato}`);
    if (!token) {
        window.location.href = "index.html?action=login";
        return;
    }

    if (boton) boton.disabled = true;
    try {
        const url = new URL(`/api/reportes/jornadas/estadisticas/${formato}`, window.location.origin);
        if (selector?.value) url.searchParams.set("institucion_id", selector.value);
        const response = await fetch(url, {
            headers: obtenerHeadersApi({ Authorization: `Bearer ${token}` }),
        });
        if (!response.ok) {
            const cuerpo = await response.json().catch(() => ({}));
            throw new Error(cuerpo.detail || `HTTP ${response.status}`);
        }

        const blobUrl = URL.createObjectURL(await response.blob());
        const enlace = document.createElement("a");
        enlace.href = blobUrl;
        enlace.download = `estadisticas_por_institucion.${formato === "excel" ? "xlsx" : "pdf"}`;
        document.body.appendChild(enlace);
        enlace.click();
        enlace.remove();
        window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
        if (estado) {
            estado.className = "col-12 small text-muted";
            estado.textContent = "";
        }
    } catch (error) {
        console.error("No se pudieron exportar las estadísticas:", error);
        if (estado) {
            estado.className = "col-12 small text-danger";
            estado.textContent = `${traducciones[idiomaActual].stats_exportError} ${error.message}`;
        }
    } finally {
        if (boton) boton.disabled = false;
    }
}

function actualizarSelectorInstituciones(instituciones, seleccionActual) {
    const selector = document.getElementById("select-institucion-estadisticas");
    if (!selector) return;
    const opcionTodas = document.createElement("option");
    opcionTodas.value = "";
    opcionTodas.textContent = traducciones[idiomaActual].stats_all;
    selector.replaceChildren(opcionTodas);
    instituciones.forEach((institucion) => {
        const opcion = document.createElement("option");
        opcion.value = institucion.institucion_id;
        opcion.textContent = institucion.nombre_institucion;
        selector.appendChild(opcion);
    });
    selector.value = seleccionActual;
}

function renderizarEstadisticasInstituciones(data) {
    const resumen = data.resumen;
    const valores = {
        "stats-jornadas": resumen.jornadas_realizadas,
        "stats-ninos": resumen.pacientes_ninos,
        "stats-adultos": resumen.pacientes_adultos,
        "stats-acompanantes": resumen.acompanantes,
        "stats-medico": resumen.personal_medico,
        "stats-apoyo": resumen.personal_apoyo,
        "stats-impacto": resumen.personas_impactadas,
    };
    Object.entries(valores).forEach(([id, valor]) => {
        document.getElementById(id).textContent = Number(valor).toLocaleString(
            idiomaActual === "es" ? "es-ES" : "en-US"
        );
    });

    const instituciones = data.instituciones;
    const grafico = document.getElementById("grafico-impacto-instituciones");
    grafico.replaceChildren();
    if (instituciones.length === 0) {
        grafico.textContent = traducciones[idiomaActual].stats_chartEmpty;
        grafico.className = "small text-muted";
    } else {
        grafico.className = "d-grid gap-3";
        grafico.appendChild(crearGraficoBarrasInstituciones(instituciones));
    }

    const tabla = document.getElementById("tabla-estadisticas-instituciones");
    tabla.replaceChildren();
    instituciones.forEach((institucion) => {
        const fila = document.createElement("tr");
        if (String(institucion.institucion_id) === String(data.institucion_id)) {
            fila.className = "table-danger";
        }
        [institucion.nombre_institucion, institucion.jornadas_realizadas, institucion.personas_impactadas]
            .forEach((valor) => {
                const celda = document.createElement("td");
                celda.textContent = String(valor);
                fila.appendChild(celda);
            });
        tabla.appendChild(fila);
    });
}

function crearGraficoBarrasInstituciones(instituciones) {
    const espacioSvg = "http://www.w3.org/2000/svg";
    const ancho = 900;
    const margenIzquierdo = 240;
    const margenDerecho = 64;
    const margenSuperior = 20;
    const margenInferior = 40;
    const altoFila = 46;
    const alto = margenSuperior + instituciones.length * altoFila + margenInferior;
    const anchoGrafico = ancho - margenIzquierdo - margenDerecho;
    const valorMaximo = Math.max(
        ...instituciones.map((item) => Number(item.personas_impactadas) || 0),
        0
    );
    const maxEje = Math.max(Math.ceil(valorMaximo / 5) * 5, 5);
    const incrementoEje = maxEje / 5;
    const svg = document.createElementNS(espacioSvg, "svg");
    svg.setAttribute("viewBox", `0 0 ${ancho} ${alto}`);
    svg.setAttribute("width", String(ancho));
    svg.setAttribute("height", String(alto));
    svg.style.width = "100%";
    svg.style.height = "auto";
    svg.setAttribute("role", "img");
    svg.setAttribute(
        "aria-label",
        traducciones[idiomaActual].stats_chart
    );
    svg.setAttribute("focusable", "false");

    const titulo = document.createElementNS(espacioSvg, "title");
    titulo.textContent = traducciones[idiomaActual].stats_chart;
    svg.appendChild(titulo);

    const graficadas = [...instituciones].sort(
        (a, b) => b.personas_impactadas - a.personas_impactadas
    );
    graficadas.forEach((institucion, indice) => {
        const y = margenSuperior + indice * altoFila;
        const nombre = document.createElementNS(espacioSvg, "text");
        nombre.setAttribute("x", String(margenIzquierdo - 12));
        nombre.setAttribute("y", String(y + 21));
        nombre.setAttribute("text-anchor", "end");
        nombre.setAttribute("font-size", "14");
        nombre.setAttribute("fill", "#343a40");
        nombre.textContent = institucion.nombre_institucion;
        const detalleNombre = document.createElementNS(espacioSvg, "title");
        detalleNombre.textContent = institucion.nombre_institucion;
        nombre.appendChild(detalleNombre);
        svg.appendChild(nombre);

        const fondo = document.createElementNS(espacioSvg, "rect");
        fondo.setAttribute("x", String(margenIzquierdo));
        fondo.setAttribute("y", String(y + 3));
        fondo.setAttribute("width", String(anchoGrafico));
        fondo.setAttribute("height", "24");
        fondo.setAttribute("rx", "5");
        fondo.setAttribute("fill", "#e9ecef");
        svg.appendChild(fondo);

        const barra = document.createElementNS(espacioSvg, "rect");
        barra.setAttribute("x", String(margenIzquierdo));
        barra.setAttribute("y", String(y + 3));
        barra.setAttribute(
            "width",
            String(anchoGrafico * institucion.personas_impactadas / maxEje)
        );
        barra.setAttribute("height", "24");
        barra.setAttribute("rx", "5");
        barra.setAttribute("fill", "#dc3545");
        svg.appendChild(barra);

        const valor = document.createElementNS(espacioSvg, "text");
        valor.setAttribute("x", String(ancho - margenDerecho + 10));
        valor.setAttribute("y", String(y + 21));
        valor.setAttribute("font-size", "14");
        valor.setAttribute("font-weight", "700");
        valor.setAttribute("fill", "#212529");
        valor.textContent = Number(institucion.personas_impactadas).toLocaleString(
            idiomaActual === "es" ? "es-ES" : "en-US"
        );
        svg.appendChild(valor);
    });

    for (let indice = 0; indice <= 5; indice += 1) {
        const x = margenIzquierdo + anchoGrafico * indice / 5;
        const linea = document.createElementNS(espacioSvg, "line");
        linea.setAttribute("x1", String(x));
        linea.setAttribute("x2", String(x));
        linea.setAttribute("y1", String(margenSuperior));
        linea.setAttribute("y2", String(alto - margenInferior + 2));
        linea.setAttribute("stroke", "#adb5bd");
        linea.setAttribute("stroke-width", "1");
        linea.setAttribute("stroke-dasharray", indice === 0 ? "0" : "3 4");
        svg.insertBefore(linea, svg.children[1]);

        const escala = document.createElementNS(espacioSvg, "text");
        escala.setAttribute("x", String(x));
        escala.setAttribute("y", String(alto - 12));
        escala.setAttribute("text-anchor", "middle");
        escala.setAttribute("font-size", "12");
        escala.setAttribute("fill", "#6c757d");
        escala.textContent = Math.round(incrementoEje * indice).toLocaleString(
            idiomaActual === "es" ? "es-ES" : "en-US"
        );
        svg.appendChild(escala);
    }
    return svg;
}

function aplicarTraducciones() {
    const dict = traducciones[idiomaActual];
    document.documentElement.lang = idiomaActual;

    document.querySelectorAll("[data-i18n]").forEach(elem => {
        const key = elem.getAttribute("data-i18n");
        if (dict[key] !== undefined) {
            elem.textContent = dict[key];
        }
    });

    document.querySelectorAll("[data-i18n-placeholder]").forEach(elem => {
        const key = elem.getAttribute("data-i18n-placeholder");
        if (dict[key] !== undefined) {
            elem.placeholder = dict[key];
        }
    });

    document.querySelectorAll("[data-i18n-alt]").forEach(elem => {
        const key = elem.getAttribute("data-i18n-alt");
        if (dict[key] !== undefined) {
            elem.alt = dict[key];
        }
    });

    document.querySelectorAll("[data-i18n-aria-label]").forEach(elem => {
        const key = elem.getAttribute("data-i18n-aria-label");
        if (dict[key] !== undefined) {
            elem.setAttribute("aria-label", dict[key]);
        }
    });

    const title = document.querySelector("title[data-i18n]");
    if (title && dict[title.dataset.i18n] !== undefined) {
        title.textContent = dict[title.dataset.i18n];
    }

    const btnLang = document.getElementById("btn-lang");
    if (btnLang) {
        const label = idiomaActual === "es" ? "English" : "Español";
        btnLang.textContent = label;
        btnLang.setAttribute("aria-label", label);
    }
}

function verificarSesion() {
    const token = localStorage.getItem("token");
    if (!token) {
        window.location.href = "index.html?action=login";
    }
}

async function cargarHistoricoJornadas(anio = "2026", jornadaId = "") {
    const token = localStorage.getItem("token");
    const tbody = document.getElementById("tabla-jornadas");

    try {
        let url = `/api/reportes/jornadas/historico?year=${anio}`;

        const response = await fetch(url, {
            method: "GET",
            headers: obtenerHeadersApi({
                "Authorization": `Bearer ${token}`,
            }),
        });

        if (!response.ok) throw new Error(`Error HTTP ${response.status}`);

        const data = await response.json();
        jornadasCargadas = data.jornadas || [];
        
        renderizarTablaJornadas(jornadasCargadas);
        actualizarSelectJornadasEspecificas(jornadasCargadas);

    } catch (error) {
        console.error("Error al obtener jornadas:", error);
        if (tbody) {
            tbody.innerHTML = `
                <tr><td colspan="5" class="text-center text-danger py-4">
                    <i class="fas fa-exclamation-triangle me-2"></i> ${traducciones[idiomaActual].error_carga}
                </td></tr>
            `;
        }
    }
}

function renderizarTablaJornadas(jornadas) {
    const tbody = document.getElementById("tabla-jornadas");
    const totalElem = document.getElementById("total-jornadas");
    jornadasVisibles = jornadas;
    const esCoordinador = localStorage.getItem("role") === "coordinador_general";
    const encabezadoAcciones = document.getElementById("th-acciones-jornadas");
    if (encabezadoAcciones) encabezadoAcciones.hidden = !esCoordinador;

    if (totalElem) {
        totalElem.innerHTML = `${jornadas.length} <span data-i18n="jornadas_encontradas">${traducciones[idiomaActual].jornadas_encontradas}</span>`;
    }

    if (!tbody) return;

    if (jornadas.length === 0) {
        tbody.innerHTML = `<tr><td colspan="${esCoordinador ? 6 : 5}" class="text-center text-muted py-4">${traducciones[idiomaActual].sin_resultados}</td></tr>`;
        aplicarTraducciones();
        return;
    }

    const filas = jornadas.map((jornada) => {
        const fila = document.createElement("tr");
        fila.style.cursor = "pointer";
        fila.addEventListener("click", () => mostrarDetallesVisita(jornada));

        const fechaFormateada = formatearFecha(jornada.fecha_hora);

        fila.innerHTML = `
            <td class="ps-3 fw-bold">#${jornada.id}</td>
            <td>${fechaFormateada}</td>
            <td class="fw-semibold text-danger">${jornada.nombre_lugar || traducciones[idiomaActual].sin_institucion}</td>
            <td>${jornada.pasillero || traducciones[idiomaActual].no_asignado}</td>
            <td><span class="badge bg-success">${traducirEstado(jornada.estado)}</span></td>
        `;
        if (esCoordinador) {
            const acciones = document.createElement("td");
            acciones.className = "text-end";
            const botonEliminar = document.createElement("button");
            botonEliminar.type = "button";
            botonEliminar.className = "btn btn-sm btn-outline-danger";
            botonEliminar.title = traducciones[idiomaActual].borrar_jornada;
            botonEliminar.setAttribute(
                "aria-label",
                `${traducciones[idiomaActual].borrar_jornada} #${jornada.id}`,
            );
            botonEliminar.innerHTML = '<i class="fas fa-trash" aria-hidden="true"></i>';
            botonEliminar.addEventListener("click", (evento) => {
                evento.stopPropagation();
                eliminarJornadaRegistrada(jornada.id, botonEliminar);
            });
            acciones.appendChild(botonEliminar);
            fila.appendChild(acciones);
        }

        return fila;
    });

    tbody.replaceChildren(...filas);
    aplicarTraducciones();
}

async function eliminarJornadaRegistrada(jornadaId, boton) {
    const traduccion = traducciones[idiomaActual];
    if (!window.confirm(
        traduccion.confirmar_borrado_jornada.replace("{id}", String(jornadaId)),
    )) return;

    boton.disabled = true;
    try {
        const token = localStorage.getItem("token");
        const response = await fetch(
            `/api/jornadas/${jornadaId}`,
            {
                method: "DELETE",
                headers: obtenerHeadersApi({ Authorization: `Bearer ${token}` }),
            },
        );
        if (!response.ok) {
            let detalle = "";
            try {
                const cuerpo = await response.json();
                detalle = typeof cuerpo.detail === "string" ? cuerpo.detail : "";
            } catch {
                detalle = "";
            }
            throw new Error(detalle || traduccion.error_borrar_jornada);
        }
        window.alert(traduccion.jornada_eliminada);
        const anio = document.getElementById("select-anio")?.value || "2026";
        cargarHistoricoJornadas(anio);
    } catch (error) {
        console.error("Error al eliminar jornada:", error);
        window.alert(error.message || traduccion.error_borrar_jornada);
        boton.disabled = false;
    }
}

function mostrarDetallesVisita(jornada) {
    jornadaDetalleActiva = jornada;
    actualizarContenidoDetalle(jornada);
    const modalElem = document.getElementById("modalDetalleJornada");
    if (modalElem) {
        bootstrap.Modal.getOrCreateInstance(modalElem).show();
    }
}

function actualizarContenidoDetalle(jornada) {
    const contenedor = document.getElementById("contenido-detalle-jornada");
    if (!contenedor) return;
    const t = traducciones[idiomaActual];
    contenedor.innerHTML = `
        <div class="row g-3">
            <div class="col-md-6"><strong>${t.detalle_id}:</strong> #${jornada.id}</div>
            <div class="col-md-6"><strong>${t.detalle_fecha}:</strong> ${formatearFecha(jornada.fecha_hora)}</div>
            <div class="col-md-6"><strong>${t.detalle_institucion}:</strong> ${jornada.nombre_lugar || t.sin_fecha}</div>
            <div class="col-md-6"><strong>${t.detalle_pasillero}:</strong> ${jornada.pasillero || t.sin_fecha}</div>
            <hr class="my-2">
            <h6 class="text-danger fw-bold mb-2"><i class="fas fa-users me-1"></i> ${t.detalle_asistencia}</h6>
            <div class="col-12"><strong>${t.detalle_voluntarios}:</strong> ${jornada.voluntarios_asistentes || t.detalle_pendiente}</div>
            <hr class="my-2">
            <h6 class="text-danger fw-bold mb-2"><i class="fas fa-chart-bar me-1"></i> ${t.detalle_metricas}</h6>
            <div class="col-md-4"><strong>${t.detalle_ninos}:</strong> ${jornada.pacientes_ninos || 0}</div>
            <div class="col-md-4"><strong>${t.detalle_adultos}:</strong> ${jornada.pacientes_adultos || 0}</div>
            <div class="col-md-4"><strong>${t.detalle_acompanantes}:</strong> ${jornada.acompanantes || 0}</div>
            <div class="col-md-4"><strong>${t.detalle_personal_medico}:</strong> ${jornada.personal_medico || 0}</div>
            <div class="col-md-4"><strong>${t.detalle_personal_apoyo}:</strong> ${jornada.personal_limpieza || 0}</div>
            <hr class="my-2">
            <h6 class="text-danger fw-bold mb-2"><i class="fas fa-info-circle me-1"></i> ${t.detalle_visita}</h6>
            <div class="col-md-6"><strong>${t.detalle_pisos}:</strong> ${jornada.pisos_visitados || t.sin_fecha}</div>
            <div class="col-md-6"><strong>${t.detalle_emergencia}:</strong> ${traducirEmergencia(jornada.emergencia)}</div>
            <div class="col-12"><strong>${t.detalle_observaciones}:</strong> ${jornada.observaciones || t.sin_fecha}</div>
        </div>
    `;
}

function actualizarSelectJornadasEspecificas(jornadas) {
    const select = document.getElementById("select-jornada");
    if (!select) return;

    const selectedValue = select.value;

    select.innerHTML = `<option value="" data-i18n="opcion_todas_jornadas">${traducciones[idiomaActual].opcion_todas_jornadas}</option>`;

    jornadas.forEach(j => {
        const option = document.createElement("option");
        option.value = j.id;
        option.textContent = `ID #${j.id} - ${j.nombre_lugar || traducciones[idiomaActual].sin_institucion} (${formatearFecha(j.fecha_hora)})`;
        select.appendChild(option);
    });

    select.value = selectedValue;
}

function traducirEstado(estado) {
    const estados = {
        programada: "estado_programada",
        pospuesta: "estado_pospuesta",
        cancelada: "estado_cancelada",
        realizada: "estado_completada",
        completada: "estado_completada"
    };
    const key = estados[(estado || "").toLowerCase()];
    return key ? traducciones[idiomaActual][key] : estado || traducciones[idiomaActual].estado_completada;
}

function traducirEmergencia(emergencia) {
    if (!emergencia) return traducciones[idiomaActual].emergencia_no;
    if (["ninguna", "none", "false"].includes(String(emergencia).toLowerCase())) {
        return traducciones[idiomaActual].emergencia_no;
    }
    if (["true"].includes(String(emergencia).toLowerCase())) {
        return idiomaActual === "es" ? "Sí" : "Yes";
    }
    return emergencia;
}

function formatearFecha(fecha) {
    if (!fecha) return traducciones[idiomaActual].sin_fecha;
    const date = new Date(fecha);
    if (Number.isNaN(date.getTime())) return fecha;
    return date.toLocaleString(idiomaActual === "es" ? "es-ES" : "en-US");
}

function exportarReporte(formato) {
    const anio = document.getElementById("select-anio").value;
    const jornadaId = document.getElementById("select-jornada").value;

    let url = `/api/reportes/jornadas/${formato}?year=${anio}`;
    if (jornadaId) {
        url += `&jornada_id=${jornadaId}`;
    }

    window.open(url, '_blank');
}

async function descargarReporteModal(formato) {
    const jornadaId = jornadaDetalleActiva?.id;
    if (!jornadaId) return;

    const token = localStorage.getItem("token");
    if (!token) {
        window.location.href = "index.html?action=login";
        return;
    }

    const boton = document.getElementById(`btn-modal-exportar-${formato}`);
    if (boton) boton.disabled = true;

    try {
        const url = new URL(`/api/reportes/jornadas/${formato}`, window.location.origin);
        url.searchParams.set("jornada_id", jornadaId);

        const response = await fetch(url, {
            headers: obtenerHeadersApi({ Authorization: `Bearer ${token}` }),
        });
        if (!response.ok) {
            let detalle = `HTTP ${response.status}`;
            const cuerpo = await response.text();
            if (cuerpo) {
                try {
                    const datos = JSON.parse(cuerpo);
                    detalle = typeof datos.detail === "string" ? datos.detail : cuerpo;
                } catch {
                    detalle = cuerpo;
                }
            }
            throw new Error(detalle);
        }

        const blobUrl = URL.createObjectURL(await response.blob());
        const enlace = document.createElement("a");
        enlace.href = blobUrl;
        enlace.download = `reporte_jornada_${jornadaId}.${formato === "excel" ? "xlsx" : "pdf"}`;
        document.body.appendChild(enlace);
        enlace.click();
        enlace.remove();
        window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
    } catch (error) {
        console.error("Error al exportar la jornada:", error);
        window.alert(`${traducciones[idiomaActual].error_exportacion}: ${error.message}`);
    } finally {
        if (boton) boton.disabled = false;
    }
}