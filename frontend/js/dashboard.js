// URL base de tu servidor backend FastAPI
const API_URL = "http://127.0.0.1:8000/api/voluntarios";

// Función para obtener y cargar la lista real de voluntarios
async function cargarMetricas() {
    try {
        const response = await fetch(API_URL);
        
        if (!response.ok) {
            throw new Error(`Error en la petición: ${response.statusText}`);
        }

        const voluntarios = await response.json();

        // 1. Actualizar contador total de voluntarios
        const totalVoluntariosEl = document.getElementById("total-voluntarios");
        if (totalVoluntariosEl) {
            totalVoluntariosEl.innerText = voluntarios.length;
        }

        // 2. Renderizar tabla en el Dashboard con la data real
        const tbody = document.getElementById("tabla-voluntarios-recientes");
        if (tbody) {
            tbody.innerHTML = "";

            if (voluntarios.length === 0) {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="5" class="text-center text-muted py-4">
                            <i class="bi bi-inbox fs-2 d-block mb-2"></i>
                            No hay voluntarios registrados aún.
                        </td>
                    </tr>`;
                return;
            }

            voluntarios.forEach(vol => {
                // Evaluamos 'activo' enviada por FastAPI (o fallback a estatus_operativo)
                const estaActivo = vol.activo !== undefined ? vol.activo : vol.estatus_operativo;
                const estatusBadge = estaActivo 
                    ? '<span class="badge bg-success">Activo</span>' 
                    : '<span class="badge bg-secondary">Inactivo</span>';

                // Leemos 'stage_name'
                const clown = vol.stage_name || vol.nombre_clown || "";
                const nombreClownTexto = (clown && clown.trim() !== "" && clown !== "string") 
                    ? clown 
                    : "Sin asignar";

                // Se usan las variables en singular: vol.nombre y vol.apellido
                const fila = `
                    <tr>
                        <td class="fw-bold">${vol.cedula}</td>
                        <td>${vol.nombre || vol.nombres} ${vol.apellido || vol.apellidos}</td>
                        <td><span class="badge bg-danger bg-opacity-10 text-danger fw-bold">${nombreClownTexto}</span></td>
                        <td>${vol.telefono}</td>
                        <td>${estatusBadge}</td>
                    </tr>`;
                tbody.innerHTML += fila;
            });
        }

    } catch (error) {
        console.error("Error al conectar con la API:", error);
        
        const tbody = document.getElementById("tabla-voluntarios-recientes");
        if (tbody) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="5" class="text-center text-danger py-3">
                        No se pudo conectar con el servidor backend FastAPI. Verifica que uvicorn esté corriendo.
                    </td>
                </tr>`;
        }
    }
}

// Cargar métricas al abrir la página
document.addEventListener("DOMContentLoaded", cargarMetricas);