const API_URL = "http://127.0.0.1:8000/api/voluntarios";

// Variable global para controlar si estamos creando o editando un registro
let voluntarioEditandoId = null;

document.addEventListener("DOMContentLoaded", () => {
    cargarVoluntarios();

    const formulario = document.getElementById("form-voluntario");
    if (formulario) {
        formulario.addEventListener("submit", guardarVoluntario);
    }
});

// -----------------------------------------------------------------------------
// 1. READ (Obtener y listar voluntarios en la tabla)
// -----------------------------------------------------------------------------
async function cargarVoluntarios() {
    try {
        const response = await fetch(API_URL);
        if (!response.ok) throw new Error("Error al consultar el servidor");

        const voluntarios = await response.json();

        const tbody = document.getElementById("tabla-voluntarios");
        if (!tbody) return;

        tbody.innerHTML = "";

        if (voluntarios.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-muted py-4">No hay voluntarios registrados. Completa el formulario para agregar uno.</td></tr>';
            return;
        }

        voluntarios.forEach((vol) => {
            const estaActivo = vol.activo !== undefined ? vol.activo : vol.estatus_operativo;
            const estatusBadge = estaActivo 
                ? '<span class="badge bg-success">Activo</span>' 
                : '<span class="badge bg-secondary">Inactivo</span>';

            const clown = vol.stage_name || vol.nombre_clown || "";
            const nombreClownTexto = (clown && clown.trim() !== "" && clown !== "string") 
                ? clown 
                : "Sin asignar";

            const primerNombre = vol.nombre || vol.nombres || "";
            const primerApellido = vol.apellido || vol.apellidos || "";

            const btnEditar = `<button class="btn btn-sm btn-outline-warning me-1" onclick="prepararEdicion(${vol.id})"><i class="bi bi-pencil"></i></button>`;
            const btnEliminar = `<button class="btn btn-sm btn-outline-danger" onclick="eliminarVoluntario(${vol.id})"><i class="bi bi-trash"></i></button>`;

            const fila = `<tr>
                <td class="fw-bold">${vol.cedula}</td>
                <td>${primerNombre} ${primerApellido}</td>
                <td><span class="badge bg-danger bg-opacity-10 text-danger">${nombreClownTexto}</span></td>
                <td>${vol.telefono}</td>
                <td>${vol.email}</td>
                <td>${estatusBadge}</td>
                <td class="text-end">${btnEditar}${btnEliminar}</td>
            </tr>`;

            tbody.innerHTML += fila;
        });

    } catch (error) {
        console.error("Error al cargar lista de voluntarios:", error);
    }
}

// -----------------------------------------------------------------------------
// 2. CREATE / UPDATE (Guardar o Modificar voluntario con validaciones)
// -----------------------------------------------------------------------------
async function guardarVoluntario(event) {
    event.preventDefault();

    const cedula = document.getElementById("input-cedula").value.trim();
    const nombre = document.getElementById("input-nombre").value.trim();
    const apellido = document.getElementById("input-apellido").value.trim();
    const telefonoInput = document.getElementById("input-telefono");
    const telefono = telefonoInput ? telefonoInput.value.trim() : "";
    const email = document.getElementById("input-email").value.trim();
    
    // Nombre artístico OPCIONAL
    const stageNameInput = document.getElementById("input-stage-name");
    const stage_name = (stageNameInput && stageNameInput.value.trim() !== "") 
        ? stageNameInput.value.trim() 
        : null;

    const inputActivo = document.getElementById("input-activo");
    const activo = inputActivo ? inputActivo.checked : true;

    if (!telefono) {
        alert("El número de teléfono es obligatorio.");
        return;
    }

    if (!cedula || !nombre || !apellido || !email) {
        alert("Por favor completa todos los campos obligatorios.");
        return;
    }

    const datosVoluntario = {
        cedula: cedula,
        nombre: nombre,
        apellido: apellido,
        stage_name: stage_name,
        telefono: telefono,
        email: email,
        activo: activo
    };

    try {
        let response;

        if (voluntarioEditandoId) {
            response = await fetch(`${API_URL}/${voluntarioEditandoId}`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(datosVoluntario)
            });
        } else {
            response = await fetch(API_URL, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(datosVoluntario)
            });
        }

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || "Error al procesar la solicitud");
        }

        alert(voluntarioEditandoId ? "Voluntario actualizado con éxito" : "Voluntario registrado con éxito");
        
        limpiarFormulario();
        cargarVoluntarios();

    } catch (error) {
        console.error("Error al guardar:", error);
        alert("Ocurrió un error: " + error.message);
    }
}

// -----------------------------------------------------------------------------
// 3. PREPARAR EDICIÓN (Cargar datos del registro en los inputs)
// -----------------------------------------------------------------------------
async function prepararEdicion(id) {
    try {
        const response = await fetch(`${API_URL}/${id}`);
        if (!response.ok) throw new Error("No se pudo obtener el registro");

        const vol = await response.json();

        document.getElementById("input-cedula").value = vol.cedula;
        document.getElementById("input-nombre").value = vol.nombre || vol.nombres || "";
        document.getElementById("input-apellido").value = vol.apellido || vol.apellidos || "";
        document.getElementById("input-email").value = vol.email;
        
        if (document.getElementById("input-telefono")) {
            document.getElementById("input-telefono").value = vol.telefono;
        }

        if (document.getElementById("input-stage-name")) {
            const clown = vol.stage_name || vol.nombre_clown || "";
            document.getElementById("input-stage-name").value = (clown && clown !== "Sin asignar") ? clown : "";
        }

        if (document.getElementById("input-activo")) {
            const estaActivo = vol.activo !== undefined ? vol.activo : vol.estatus_operativo;
            document.getElementById("input-activo").checked = Boolean(estaActivo);
        }

        voluntarioEditandoId = id;

        const btnSubmit = document.getElementById("btn-guardar");
        if (btnSubmit) btnSubmit.innerText = "Actualizar Voluntario";

    } catch (error) {
        console.error("Error al cargar voluntario:", error);
    }
}

// -----------------------------------------------------------------------------
// 4. DELETE (Eliminar voluntario por ID)
// -----------------------------------------------------------------------------
async function eliminarVoluntario(id) {
    if (!confirm("¿Estás seguro de que deseas eliminar este voluntario?")) return;

    try {
        const response = await fetch(`${API_URL}/${id}`, {
            method: "DELETE"
        });

        if (!response.ok) throw new Error("Error al eliminar el registro");

        alert("Voluntario eliminado correctamente");
        cargarVoluntarios();

    } catch (error) {
        console.error("Error al eliminar:", error);
        alert("No se pudo eliminar el voluntario.");
    }
}

// -----------------------------------------------------------------------------
// AUXILIAR: Limpiar campos de texto del formulario
// -----------------------------------------------------------------------------
function limpiarFormulario() {
    voluntarioEditandoId = null;
    const formulario = document.getElementById("form-voluntario");
    if (formulario) formulario.reset();

    const btnSubmit = document.getElementById("btn-guardar");
    if (btnSubmit) btnSubmit.innerText = "Guardar Voluntario";
}