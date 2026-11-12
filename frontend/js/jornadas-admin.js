const ADMIN_API_URL = "/api";
let institucionesJornada = [];
let pasillerosJornada = [];
let jornadasAdmin = [];
let jornadaIdPorPosponer = null;

document.addEventListener("DOMContentLoaded", () => {
    if (!verificarAccesoCoordinador()) return;

    document.getElementById("form-jornada").addEventListener("submit", crearJornada);
    document.getElementById("form-importar-jornadas").addEventListener("submit", importarJornadas);
    document.getElementById("form-posponer-jornada").addEventListener("submit", confirmarPosponerJornada);
    document.getElementById("jornada-pasillero-busqueda").addEventListener("input", filtrarPasilleros);
    document.getElementById("jornada-fecha-hora").addEventListener("focus", actualizarMinimoFechaJornada);
    document.getElementById("jornada-fecha-hora").addEventListener("input", (event) => {
        event.currentTarget.setCustomValidity("");
    });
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
        const [institucionesResponse, pasillerosResponse, jornadasResponse] = await Promise.all([
            fetch(`${ADMIN_API_URL}/instituciones/`, { headers }),
            fetch(`${ADMIN_API_URL}/jornadas/pasilleros-disponibles`, { headers }),
            fetch(`${ADMIN_API_URL}/jornadas/`, { headers }),
        ]);
        [institucionesJornada, pasillerosJornada, jornadasAdmin] = await Promise.all([
            leerRespuesta(institucionesResponse),
            leerRespuesta(pasillerosResponse),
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
    pasillerosJornada.forEach((pasillero) => {
        const nombre = [pasillero.nombre, pasillero.apellido].filter(Boolean).join(" ");
        const etiqueta = pasillero.tipo === "coordinador_general"
            ? `${nombre} (${t("historico.coordinatorRole")})`
            : nombre;
        selectorPasillero.add(new Option(etiqueta, `${pasillero.tipo}:${pasillero.id}`));
    });
    selectorInstitucion.value = institucionSeleccionada;
    selectorPasillero.value = pasilleroSeleccionado;
    if (document.getElementById("jornada-pasillero-busqueda").value) {
        filtrarPasilleros();
    }
}

function filtrarPasilleros() {
    const busqueda = document.getElementById("jornada-pasillero-busqueda")
        .value.toLowerCase().trim();
    const selectorPasillero = document.getElementById("jornada-pasillero");
    let primeraCoincidencia = null;

    Array.from(selectorPasillero.options).forEach((opcion) => {
        if (!opcion.value) {
            opcion.hidden = false;
            return;
        }

        const coincide = opcion.textContent.toLowerCase().includes(busqueda);
        opcion.hidden = !coincide;
        if (coincide && !primeraCoincidencia) {
            primeraCoincidencia = opcion;
        }
    });

    if (busqueda && primeraCoincidencia) {
        selectorPasillero.value = primeraCoincidencia.value;
        selectorPasillero.dispatchEvent(new Event("change", { bubbles: true }));
    } else if (!busqueda) {
        selectorPasillero.value = "";
        selectorPasillero.dispatchEvent(new Event("change", { bubbles: true }));
    }
}

function habilitarFormulario() {
    const hayInstitucionesActivas = institucionesJornada.some((item) => item.is_active);
    ["jornada-institucion", "jornada-fecha-hora", "jornada-pasillero", "jornada-instrucciones"]
        .forEach((id) => {
            document.getElementById(id).disabled = !hayInstitucionesActivas;
        });
    actualizarMinimoFechaJornada();
    document.getElementById("btn-crear-jornada").disabled = !hayInstitucionesActivas;

    if (!hayInstitucionesActivas) {
        mostrarMensaje(t("journeys.catalogEmpty"), "warning");
    }
}

function actualizarMinimoFechaJornada() {
    const ahora = new Date();
    const minimo = new Date(Math.ceil(ahora.getTime() / 60000) * 60000);
    const fechaMinima = [
        minimo.getFullYear(),
        String(minimo.getMonth() + 1).padStart(2, "0"),
        String(minimo.getDate()).padStart(2, "0"),
    ].join("-") + `T${String(minimo.getHours()).padStart(2, "0")}:${String(minimo.getMinutes()).padStart(2, "0")}`;
    document.getElementById("jornada-fecha-hora").min = fechaMinima;
}

function actualizarInterfazIdioma() {
    llenarSelectores();
    renderizarJornadas();
}

async function crearJornada(event) {
    event.preventDefault();
    const form = event.currentTarget;
    actualizarMinimoFechaJornada();
    const campoFechaHora = document.getElementById("jornada-fecha-hora");
    campoFechaHora.setCustomValidity(
        campoFechaHora.value && new Date(campoFechaHora.value).getTime() <= Date.now()
            ? t("journeys.futureDateRequired")
            : "",
    );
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
                ...construirReferenciaPasillero(
                    document.getElementById("jornada-pasillero").value,
                ),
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

function construirReferenciaPasillero(valorSeleccionado) {
    if (!valorSeleccionado) {
        return { Pasillero_id: null, Pasillero_coordinador_id: null };
    }
    const [tipo, id] = valorSeleccionado.split(":");
    return tipo === "coordinador_general"
        ? { Pasillero_id: null, Pasillero_coordinador_id: Number(id) }
        : { Pasillero_id: Number(id), Pasillero_coordinador_id: null };
}

async function importarJornadas(event) {
    event.preventDefault();
    const archivo = document.getElementById("archivo-importar-jornadas").files[0];
    if (!archivo) return;

    const boton = document.getElementById("btn-importar-jornadas");
    const textoBoton = boton.querySelector("span");
    const resultado = document.getElementById("resultado-importar-jornadas");
    const resumen = document.getElementById("resumen-importar-jornadas");
    const errores = document.getElementById("errores-importar-jornadas");
    boton.disabled = true;
    textoBoton.textContent = t("journeys.importing");
    resultado.hidden = true;
    errores.replaceChildren();

    try {
        const formulario = new FormData();
        formulario.append("archivo", archivo);
        const response = await fetch(`${ADMIN_API_URL}/jornadas/importar`, {
            method: "POST",
            headers: {
                Authorization: `Bearer ${localStorage.getItem("token")}`,
                "ngrok-skip-browser-warning": "69420",
            },
            body: formulario,
        });
        const importacion = await leerRespuesta(response);
        if (!Number.isInteger(importacion.importadas) || !Array.isArray(importacion.errores)) {
            throw new Error(t("journeys.importRequestError"));
        }

        resumen.textContent = importacion.errores.length
            ? t("journeys.importResultErrors", {
                count: importacion.importadas,
                errors: importacion.errores.length,
            })
            : t("journeys.importResult", { count: importacion.importadas });
        importacion.errores.forEach((errorFila) => {
            const elemento = document.createElement("li");
            elemento.textContent = t("journeys.importRowError", {
                row: errorFila.fila,
                error: errorFila.error,
            });
            errores.appendChild(elemento);
        });
        resultado.className = `alert mt-3 ${importacion.errores.length ? "alert-warning" : "alert-success"}`;
        resultado.hidden = false;
        document.getElementById("archivo-importar-jornadas").value = "";
        mostrarMensaje(resumen.textContent, importacion.errores.length ? "warning" : "success");

        try {
            await cargarJornadas();
        } catch (error) {
            console.error("Las jornadas se importaron, pero no se pudo actualizar la tabla:", error);
            mostrarMensaje(t("journeys.importRefreshError"), "warning");
        }
    } catch (error) {
        console.error("No se pudieron importar las jornadas:", error);
        resultado.className = "alert alert-danger mt-3";
        resumen.textContent = error.message || t("journeys.importRequestError");
        resultado.hidden = false;
    } finally {
        boton.disabled = false;
        textoBoton.textContent = t("journeys.importSubmit");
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
            const pasillero = pasillerosJornada.find(
                (item) => item.id === (
                    jornada.Pasillero_coordinador_id || jornada.Pasillero_id
                ) && item.tipo === (
                    jornada.Pasillero_coordinador_id
                        ? "coordinador_general"
                        : "voluntario"
                )
            );
            agregarCelda(
                fila,
                pasillero
                    ? `${[pasillero.nombre, pasillero.apellido].filter(Boolean).join(" ")}${
                        pasillero.tipo === "coordinador_general"
                            ? ` (${t("historico.coordinatorRole")})`
                            : ""
                    }`
                    : [jornada.pasillero_nombre, jornada.pasillero_apellido]
                        .filter(Boolean).join(" ") || "—"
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
            grupoAcciones.className = "d-inline-flex flex-wrap justify-content-end gap-2";
            if (jornada.estado === "programada" || jornada.estado === "pospuesta") {
                const selectorPasillero = document.createElement("select");
                selectorPasillero.className = "form-select form-select-sm";
                selectorPasillero.setAttribute(
                    "aria-label",
                    t("journeys.assignPasillero"),
                );
                selectorPasillero.style.minWidth = "180px";
                selectorPasillero.add(
                    new Option(t("volunteers.unassigned"), ""),
                );
                pasillerosJornada.forEach((pasillero) => {
                    selectorPasillero.add(new Option(
                        `${[pasillero.nombre, pasillero.apellido].filter(Boolean).join(" ")}${
                            pasillero.tipo === "coordinador_general"
                                ? ` (${t("historico.coordinatorRole")})`
                                : ""
                        }`,
                        `${pasillero.tipo}:${pasillero.id}`,
                    ));
                });
                selectorPasillero.value = jornada.Pasillero_coordinador_id
                    ? `coordinador_general:${jornada.Pasillero_coordinador_id}`
                    : jornada.Pasillero_id
                        ? `voluntario:${jornada.Pasillero_id}`
                        : "";
                grupoAcciones.appendChild(selectorPasillero);

                const botonAsignar = document.createElement("button");
                botonAsignar.type = "button";
                botonAsignar.className = "btn btn-sm btn-outline-primary";
                botonAsignar.textContent = t("journeys.assignPasillero");
                botonAsignar.addEventListener(
                    "click",
                    () => asignarPasillero(jornada.id, selectorPasillero, botonAsignar),
                );
                grupoAcciones.appendChild(botonAsignar);

                const boton = document.createElement("button");
                boton.type = "button";
                boton.className = "btn btn-sm btn-outline-warning";
                boton.textContent = t("journeys.postpone");
                boton.addEventListener("click", () => abrirModalPosponer(jornada.id));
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

async function asignarPasillero(jornadaId, selector, boton) {
    boton.disabled = true;
    try {
        const response = await fetch(
            `${ADMIN_API_URL}/jornadas/${jornadaId}/pasillero`,
            {
                method: "PATCH",
                headers: {
                    ...obtenerHeadersCoordinador(),
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    pasillero_id: selector.value
                        ? Number(selector.value.split(":")[1])
                        : null,
                    pasillero_tipo: selector.value
                        ? selector.value.split(":")[0]
                        : null,
                }),
            },
        );
        await leerRespuesta(response);
        mostrarMensaje(t("journeys.assignmentSuccess"), "success");
        await cargarJornadas();
    } catch (error) {
        console.error("No se pudo asignar el pasillero:", error);
        mostrarMensaje(error.message || t("journeys.assignmentError"), "danger");
        boton.disabled = false;
    }
}

function abrirModalPosponer(jornadaId) {
    jornadaIdPorPosponer = jornadaId;
    const ahora = new Date();
    ahora.setSeconds(0, 0);
    ahora.setMinutes(ahora.getMinutes() + 1);
    const minimo = [
        ahora.getFullYear(),
        String(ahora.getMonth() + 1).padStart(2, "0"),
        String(ahora.getDate()).padStart(2, "0"),
    ].join("-") + `T${String(ahora.getHours()).padStart(2, "0")}:${String(ahora.getMinutes()).padStart(2, "0")}`;
    const campoFechaHora = document.getElementById("jornada-nueva-fecha-hora");
    campoFechaHora.min = minimo;
    campoFechaHora.value = "";
    bootstrap.Modal.getOrCreateInstance(
        document.getElementById("modal-posponer-jornada"),
    ).show();
}

async function confirmarPosponerJornada(event) {
    event.preventDefault();
    const campoFechaHora = document.getElementById("jornada-nueva-fecha-hora");
    const fechaHora = campoFechaHora.value;
    if (!fechaHora || new Date(fechaHora).getTime() <= Date.now()) {
        campoFechaHora.setCustomValidity(t("journeys.futureDateRequired"));
        campoFechaHora.reportValidity();
        return;
    }
    campoFechaHora.setCustomValidity("");
    const boton = document.getElementById("btn-confirmar-posponer");
    boton.disabled = true;
    boton.textContent = t("journeys.postponing");
    let actualizado = false;
    try {
        const response = await fetch(`${ADMIN_API_URL}/jornadas/${jornadaIdPorPosponer}`, {
            method: "PATCH",
            headers: {
                ...obtenerHeadersCoordinador(),
                "Content-Type": "application/json",
            },
            body: JSON.stringify({ estado: "pospuesta", fecha_hora: fechaHora }),
        });
        const resultado = await leerRespuesta(response);
        actualizado = true;
        bootstrap.Modal.getOrCreateInstance(
            document.getElementById("modal-posponer-jornada"),
        ).hide();
        mostrarMensaje(
            resultado.destinatarios_notificacion === 0
                ? t("journeys.postponeNoConfirmed")
                : resultado.errores_notificacion > 0
                    ? t("journeys.postponeEmailFailure", {
                        failed: resultado.errores_notificacion,
                        count: resultado.destinatarios_notificacion,
                    })
                    : t("journeys.postponeSuccess", {
                        count: resultado.destinatarios_notificacion,
                    }),
            resultado.errores_notificacion > 0 ? "warning" : "success",
        );
        await cargarJornadas();
    } catch (error) {
        console.error("No se pudo posponer la jornada:", error);
        mostrarMensaje(
            actualizado
                ? t("journeys.postponeRefreshError")
                : error.message || t("journeys.postponeError"),
            actualizado ? "warning" : "danger",
        );
    } finally {
        boton.disabled = false;
        boton.textContent = t("journeys.postponeConfirm");
        if (actualizado) jornadaIdPorPosponer = null;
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
