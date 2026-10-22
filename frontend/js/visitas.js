const REPORTES_URL = "http://127.0.0.1:8000/api/reportes/jornadas";

let jornadasCargadas = [];

document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("form-filtro-reporte").addEventListener("submit", (e) => {
        e.preventDefault();
        cargarHistoricoJornadas();
    });

    document.getElementById("btn-recargar-visitas").addEventListener("click", cargarHistoricoJornadas);

    document.getElementById("btn-exportar-excel").addEventListener("click", () => descargarReporte("excel"));
    document.getElementById("btn-exportar-pdf").addEventListener("click", () => descargarReporte("pdf"));

    document.getElementById("select-jornada").addEventListener("change", actualizarTextoExportacion);
    document.getElementById("select-anio").addEventListener("change", cargarHistoricoJornadas);

    cargarHistoricoJornadas();
});

function obtenerHeadersAutorizacion(headers = {}) {
    const token = localStorage.getItem("token");
    const rol = localStorage.getItem("role");

    if (!token || rol !== "coordinador_general") {
        throw new Error("Se requieren permisos de Coordinador General para esta sección.");
    }

    return { ...headers, Authorization: `Bearer ${token}` };
}

async function cargarHistoricoJornadas() {
    const year = document.getElementById("select-anio").value;
    const url = year ? `${REPORTES_URL}/historico?year=${year}` : `${REPORTES_URL}/historico`;

    mostrarEstadoTabla("Cargando histórico de jornadas...");

    try {
        const response = await fetch(url, {
            headers: obtenerHeadersAutorizacion(),
        });

        if (!response.ok) {
            if (response.status === 403) {
                throw new Error("Acceso denegado. No tienes permisos de Coordinador General.");
            }
            throw new Error("Error al obtener las jornadas del backend.");
        }

        const data = await response.json();
        jornadasCargadas = data.jornadas || [];
        
        renderizarTablaJornadas(jornadasCargadas);
        poblarDesplegableJornadas(jornadasCargadas);
        actualizarTextoExportacion();

    } catch (error) {
        console.error("Error al cargar jornadas:", error);
        mostrarEstadoTabla(error.message || "No se pudieron cargar las jornadas.", "danger");
    }
}

function renderizarTablaJornadas(jornadas) {
    const tbody = document.getElementById("tabla-jornadas");
    const totalElem = document.getElementById("total-jornadas");

    totalElem.textContent = `${jornadas.length} jornada(s) encontrada(s)`;

    if (jornadas.length === 0) {
        mostrarEstadoTabla("No se encontraron jornadas para los filtros seleccionados.");
        return;
    }

    const filas = jornadas.map((jornada) => {
        const fila = document.createElement("tr");

        const fechaFormateada = jornada.fecha_hora 
            ? new Date(jornada.fecha_hora).toLocaleString("es-ES") 
            : "N/A";

        fila.innerHTML = `
            <td class="fw-bold">#${jornada.id}</td>
            <td>${fechaFormateada}</td>
            <td class="fw-semibold text-danger">${jornada.nombre_lugar || "Sin institución"}</td>
            <td><span class="badge bg-success">${jornada.estado}</span></td>
        `;

        return fila;
    });

    tbody.replaceChildren(...filas);
}

function poblarDesplegableJornadas(jornadas) {
    const selectJornada = document.getElementById("select-jornada");
    
    selectJornada.innerHTML = '<option value="">Todas las jornadas del año (Reporte General)</option>';

    jornadas.forEach((j) => {
        const fecha = j.fecha_hora ? new Date(j.fecha_hora).toLocaleDateString("es-ES") : "";
        const option = document.createElement("option");
        option.value = j.id;
        option.textContent = `Jornada #${j.id} - ${fecha}`;
        selectJornada.appendChild(option);
    });
}

function mostrarEstadoTabla(mensaje, tipo = "muted") {
    const tbody = document.getElementById("tabla-jornadas");
    tbody.innerHTML = `<tr><td colspan="4" class="text-center text-${tipo} py-4">${mensaje}</td></tr>`;
}

function actualizarTextoExportacion() {
    const jornadaId = document.getElementById("select-jornada").value;
    const anio = document.getElementById("select-anio").value;
    const textoResumen = document.getElementById("texto-resumen-exportacion");

    if (jornadaId) {
        textoResumen.textContent = `Se exportará únicamente el reporte de la jornada específica #${jornadaId}.`;
    } else if (anio) {
        textoResumen.textContent = `Se exportará el reporte consolidado de todas las jornadas del año ${anio}.`;
    } else {
        textoResumen.textContent = "Seleccione una jornada o un año para proceder con la exportación.";
    }
}

async function descargarReporte(formato) {
    const jornadaId = document.getElementById("select-jornada").value;
    const anio = document.getElementById("select-anio").value;

    if (!jornadaId && !anio) {
        alert("Debe seleccionar una jornada específica o un año para exportar el reporte.");
        return;
    }

    let queryParam = jornadaId ? `jornada_id=${jornadaId}` : `year=${anio}`;
    const endpointUrl = `${REPORTES_URL}/${formato}?${queryParam}`;

    try {
        const response = await fetch(endpointUrl, {
            headers: obtenerHeadersAutorizacion(),
        });

        if (!response.ok) {
            throw new Error("Ocurrió un problema al solicitar el reporte al servidor.");
        }

        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `reporte_jornadas_${anio || 'especifico'}.${formato === 'excel' ? 'xlsx' : 'pdf'}`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);

    } catch (error) {
        console.error(`Error al exportar en ${formato}:`, error);
        alert(error.message || "Error al conectar con el backend de reportes.");
    }
}