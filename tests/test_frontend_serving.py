from fastapi import status


def test_historico_es_servicio_desde_el_montaje_estatico(client):
    response = client.get("/historico.html")

    assert response.status_code == status.HTTP_200_OK
    assert "Histórico Operativo" in response.text
    assert 'id="btn-nueva-jornada"' in response.text
    assert 'id="btn-importar-excel"' in response.text
    assert 'id="btn-exportar-excel"' in response.text
    assert 'id="btn-exportar-pdf"' in response.text
    assert 'id="modalDetalleJornada"' in response.text
    assert 'id="btn-detalle-excel"' in response.text
    assert 'id="btn-detalle-pdf"' in response.text
    assert 'id="input-observaciones-volcada"' in response.text
    assert 'id="input-asistentes"' in response.text
    assert 'id="select-pasillero" class="form-select" required' in response.text
    assert 'id="selectAnio"' in response.text
    assert 'id="buscar-jornada"' in response.text
    assert (
        '<label for="buscar-jornada" class="form-label fw-semibold"'
        in response.text
    )
    assert 'class="col-md-6">\r\n                                <label for="buscar-jornada"' in response.text
    assert 'id="btn-filtrar"' not in response.text
    assert 'id="stat-jornadas"' in response.text
    assert 'id="stat-pacientes-ninos"' in response.text
    assert 'id="stat-pacientes-adultos"' in response.text
    assert 'id="stat-total-visitas"' in response.text
    assert 'id="ranking-instituciones"' in response.text
    assert 'id="registros-tab"' in response.text
    assert 'id="estadisticas-tab"' in response.text
    assert 'id="registros-pane"' in response.text
    assert 'id="estadisticas-pane"' in response.text
    assert 'id="filtro-institucion-estadisticas"' in response.text
    assert 'id="filtro-institucion-estadisticas" class="form-select"></select>' in response.text
    assert (
        '<div class="col-12 col-md-6">\r\n'
        '                                <label for="filtro-institucion-estadisticas"'
        in response.text
    )
    assert 'id="buscar-institucion-estadisticas"' not in response.text
    assert 'id="btn-todas-instituciones"' not in response.text
    assert "20261106-selector-estadisticas" in response.text
    assert 'id="grafico-instituciones"' in response.text
    assert "chart.js@4.4.7" in response.text
    panel_registros = response.text.split('id="registros-pane"', 1)[1].split(
        'id="estadisticas-pane"', 1
    )[0]
    panel_estadisticas = response.text.split('id="estadisticas-pane"', 1)[1].split(
        "</section>", 1
    )[0]
    assert 'id="btn-nueva-jornada"' in panel_registros
    assert 'id="selectAnio"' in panel_registros
    assert 'id="tabla-jornadas-registradas"' in panel_registros
    assert 'id="stat-jornadas"' not in panel_registros
    assert 'id="stat-jornadas"' in panel_estadisticas
    assert 'id="ranking-instituciones"' in response.text
    assert 'data-i18n="historico.impactRankingTitle"' in response.text
    assert 'id="select-jornada-especifica"' not in response.text
    assert 'src="js/i18n.js?v=' in response.text
    historico_js = client.get("/js/historico.js")
    assert historico_js.status_code == status.HTTP_200_OK
    assert '"/api/jornadas/historico"' in historico_js.text
    assert "historico/importar" in historico_js.text
    assert '"change"' in historico_js.text
    assert 'addEventListener("input"' in historico_js.text
    assert (
        "String(jornada.id) === busqueda" in historico_js.text
    )
    assert "toLocaleDateString" in historico_js.text
    assert "toLocaleString" not in historico_js.text.split(
        "function obtenerJornadasFiltradas()", 1
    )[1].split("function normalizarTexto", 1)[0]
    assert "20261106-selector-estadisticas" in response.text
    assert 'institucion.className = "fw-bold"' in historico_js.text
    assert "fetchReporteAutenticado" in historico_js.text
    assert "new Set(jornadasRegistradas" in historico_js.text
    assert "actualizarEstadisticas(jornadas)" in historico_js.text
    assert "actualizarRankingInstituciones(jornadas)" in historico_js.text
    assert "shown.bs.tab" in historico_js.text
    assert "obtenerJornadasEstadisticasFiltradas" in historico_js.text
    assert "llenarFiltroInstitucionEstadisticas" in historico_js.text
    assert "return jornadasRegistradas;" in historico_js.text
    assert "renderizarEstadisticas" in historico_js.text
    assert "historico.impactRankingValues" in historico_js.text
    assert "window.I18n?.apply()" in historico_js.text
    assert '"/api/jornadas/pasilleros-disponibles"' in historico_js.text
    assert "historico.attendeeNameError" in historico_js.text
    assert "jornadaCreada.fecha_hora" in historico_js.text
    assert 'optionTodos.value = "";' in historico_js.text
    assert 'optionTodos.textContent = t("historico.allYears");' in historico_js.text
    voluntarios_js = client.get("/js/voluntarios.js")
    assert voluntarios_js.status_code == status.HTTP_200_OK
    assert "llenarSelectorAnioHistorialVoluntario();" in voluntarios_js.text
    assert "[...new Set(aniosVisitas)].sort((a, b) => b - a)" in voluntarios_js.text
    assert "visitaMasReciente.getFullYear()" in voluntarios_js.text
    assert "visitaMasReciente.getMonth() / 3" in voluntarios_js.text
    traducciones = client.get("/js/i18n.js")
    assert traducciones.status_code == status.HTTP_200_OK
    assert '"historico.allYears": "Todos los años"' in traducciones.text
    assert 'historico.transcriptionObservations' in traducciones.text
    assert "configurarRenovacionSesion" in traducciones.text


def test_portal_voluntario_desbloquea_control_pasillero_en_vivo(client):
    portal = client.get("/convocatorias")
    portal_js = client.get("/js/convocatorias.js")

    assert portal.status_code == status.HTTP_200_OK
    assert 'id="nav-voluntarios-cg"' in portal.text
    assert 'href="voluntarios.html"' in portal.text
    assert "20261106-nav-voluntarios-cg" in portal.text
    assert 'id="acceso-panel-pasillero"' in portal.text
    assert 'id="iframe-panel-pasillero"' in portal.text
    assert portal_js.status_code == status.HTTP_200_OK
    assert 'role !== "coordinador_general"' in portal_js.text
    assert "window.setInterval(cargarAccesoPanelPasillero, 15000)" in portal_js.text


def test_inicio_muestra_dashboard_y_login(client):
    inicio = client.get("/")
    login = client.get("/index.html?action=login")

    assert inicio.status_code == status.HTTP_200_OK
    assert login.status_code == status.HTTP_200_OK
    assert "Doctor Yaso - Inicio" in inicio.text
    assert 'id="modalLogin"' in login.text
    assert 'href="voluntarios.html"' not in inicio.text
    assert 'href="jornadas-admin.html"' not in inicio.text
    assert 'href="historico.html"' not in inicio.text
    assert "Iniciar sesión CG" in inicio.text
    assert "Iniciar sesión Voluntario" in inicio.text


def test_ruta_anterior_de_visitas_redirige_al_historico(client):
    response = client.get("/frontend/visitas.html", follow_redirects=False)

    assert response.status_code == status.HTTP_307_TEMPORARY_REDIRECT
    assert response.headers["location"] == "/historico.html"


def test_ruta_corta_anterior_de_visitas_redirige_al_historico(client):
    response = client.get("/visitas.html", follow_redirects=False)

    assert response.status_code == status.HTTP_307_TEMPORARY_REDIRECT
    assert response.headers["location"] == "/historico.html"
