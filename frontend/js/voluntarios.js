const API_URL = "http://127.0.0.1:8000";
let listaVoluntariosCache = []; // Para almacenamiento local y búsquedas rápidas

document.addEventListener("DOMContentLoaded", cargarVoluntarios);

// 1. Obtener la lista desde la API de FastAPI
async function cargarVoluntarios() {
    try {
        const response = await fetch(`${API_URL}/voluntarios`);
        
        if (!response.ok) throw new Error("Endpoint no disponible");
        
        listaVoluntariosCache = await response.json();
        renderizarTabla(listaVoluntariosCache);
    } catch (error) {
        console.warn("No se pudo conectar a la API de FastAPI o devolvió error. Mostrando lista vacía:", error);
        listaVoluntariosCache = [];
        renderizarTabla(listaVoluntariosCache);
    }
}

// 2. Renderizar filas en la tabla HTML
function renderizarTabla(voluntarios) {
    const tbody = document.getElementById("tabla-voluntarios");
    tbody.innerHTML = "";

    if (!voluntarios || voluntarios.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="5" class="text-center py-4 text-muted">
                    <i class="bi bi-inbox fs-3 d-block mb-2"></i>
                    No se encontraron voluntarios registrados.
                </td>
            </tr>`;
        return;
    }

    voluntarios.forEach(v => {
        // Mostramos nombre (artístico / payaso) y apellido (nombre real)
        const nombrePayaso = v.nombre || "Sin nombre";
        const nombreReal = v.apellido || "";

        tbody.innerHTML += `
            <tr>
                <td class="ps-4">
                    <div class="fw-bold text-danger">${nombrePayaso}</div>
                    <small class="text-muted">${nombreReal}</small>
                </td>
                <td>${v.cedula}</td>
                <td>${v.telefono || 'N/A'}</td>
                <td>
                    <span class="badge bg-success-subtle text-success border border-success px-2 py-1">
                        Activo
                    </span>
                </td>
                <td class="text-end pe-4">
                    <button class="btn btn-sm btn-outline-danger me-1" onclick="cargarParaEditar(${v.id})" title="Editar">
                        <i class="bi bi-pencil-fill"></i>
                    </button>
                </td>
            </tr>
        `;
    });
}

// 3. Preparar formulario para un nuevo registro
function prepararFormularioNuevo() {
    document.getElementById("modalVoluntarioTitulo").innerText = "Registrar Voluntario";
    document.getElementById("form-voluntario").reset();
    document.getElementById("voluntario-id").value = "";
    document.getElementById("cedula").value = "";
}

// 4. Cargar datos para editar
function cargarParaEditar(id) {
    const voluntario = listaVoluntariosCache.find(v => v.id === id);
    if (!voluntario) return;

    document.getElementById("modalVoluntarioTitulo").innerText = "Editar Voluntario";
    document.getElementById("voluntario-id").value = voluntario.id;
    document.getElementById("nombre-artistico").value = voluntario.nombre || "";
    document.getElementById("nombre-real").value = voluntario.apellido || "";
    
    // Si la cédula ya trae "V-", se la quitamos para mostrar solo los números en el input
    let cedulaPura = voluntario.cedula || "";
    if (cedulaPura.startsWith("V-")) {
        cedulaPura = cedulaPura.replace("V-", "");
    }
    document.getElementById("cedula").value = cedulaPura;
    document.getElementById("telefono").value = voluntario.telefono || "";

    const modal = new bootstrap.Modal(document.getElementById('modalVoluntario'));
    modal.show();
}

// 5. Enviar el formulario a FastAPI (POST / PUT)
document.getElementById("form-voluntario").addEventListener("submit", async (e) => {
    e.preventDefault();
    
    const id = document.getElementById("voluntario-id").value;
    
    // Le agregamos la V- automáticamente si el usuario no la escribió
    let cedulaInput = document.getElementById("cedula").value.trim();
    if (!cedulaInput.startsWith("V-")) {
        cedulaInput = "V-" + cedulaInput;
    }

    // Mapeo exacto con schemas.py (nombre, apellido, cedula)
    const datos = {
        nombre: document.getElementById("nombre-artistico").value,
        apellido: document.getElementById("nombre-real").value,
        cedula: cedulaInput,
        telefono: document.getElementById("telefono").value
    };

    const metodo = id ? "PUT" : "POST";
    const url = id ? `${API_URL}/voluntarios/${id}` : `${API_URL}/voluntarios`;

    try {
        const response = await fetch(url, {
            method: metodo,
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(datos)
        });

        if (response.ok) {
            // Ocultar modal
            const modalEl = document.getElementById('modalVoluntario');
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();
            
            // Recargar la tabla con la respuesta de la base de datos
            cargarVoluntarios();
        } else {
            const errorData = await response.json();
            console.error("Error devuelto por la API:", errorData);
            alert("No se pudo guardar el voluntario. Revisa que los campos cumplan los formatos requeridos.");
        }
    } catch (err) {
        console.error("Error en la petición:", err);
        alert("No se pudo conectar con la API de FastAPI.");
    }
});

// 6. Buscador en tiempo real
function filtrarTabla() {
    const texto = document.getElementById("input-buscar").value.toLowerCase();
    const filtrados = listaVoluntariosCache.filter(v => 
        (v.nombre && v.nombre.toLowerCase().includes(texto)) ||
        (v.apellido && v.apellido.toLowerCase().includes(texto)) ||
        (v.cedula && v.cedula.toLowerCase().includes(texto))
    );
    renderizarTabla(filtrados);
}