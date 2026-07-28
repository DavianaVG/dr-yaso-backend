// URL base de tu servidor backend FastAPI
const API_URL = "http://127.0.0.1:8000";

// Función para obtener y mostrar los datos del dashboard
async function cargarMetricas() {
    try {
        // Hacemos la petición GET a la raíz o al endpoint correspondiente
        const response = await fetch(`${API_URL}/`);
        const data = await response.json();

        console.log("Respuesta del servidor:", data);

        // Por ahora simulamos los contadores si aún no tienes endpoints de métricas listos
        document.getElementById("total-voluntarios").innerText = data.total_voluntarios || "12";
        document.getElementById("total-visitas").innerText = data.total_visitas || "5";
        document.getElementById("total-impactados").innerText = data.total_impactados || "140";

    } catch (error) {
        console.error("Error al conectar con la API:", error);
        alert("No se pudo conectar con el servidor FastAPI. Verifica que uvicorn esté corriendo.");
    }
}

// Ejecutar la función apenas cargue la página
document.addEventListener("DOMContentLoaded", cargarMetricas);