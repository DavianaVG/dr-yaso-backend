import io
import textwrap
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session
from sqlalchemy import and_, extract, func
from app import database, dependencies, models
from app.volunteer_history import HistorialVoluntarioRecord, obtener_historial_voluntario
import openpyxl

router = APIRouter(prefix="/api/reportes", tags=["Reportes"])


def _obtener_estadisticas_por_institucion(institucion_id: int | None, db: Session):
    if institucion_id is not None and not db.query(models.Institucion.id).filter(
        models.Institucion.id == institucion_id
    ).first():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Institución no encontrada.",
        )

    registros = db.query(
        models.Institucion.id.label("institucion_id"),
        models.Institucion.nombre_lugar.label("nombre_institucion"),
        func.count(models.Jornada.id).label("jornadas_realizadas"),
        func.coalesce(func.sum(models.Jornada.pacientes_ninos), 0).label("pacientes_ninos"),
        func.coalesce(func.sum(models.Jornada.pacientes_adultos), 0).label("pacientes_adultos"),
        func.coalesce(func.sum(models.Jornada.acompanantes), 0).label("acompanantes"),
        func.coalesce(func.sum(models.Jornada.personal_medico), 0).label("personal_medico"),
        func.coalesce(func.sum(models.Jornada.personal_apoyo), 0).label("personal_apoyo"),
    ).outerjoin(
        models.Jornada,
        and_(
            models.Jornada.lugar_id == models.Institucion.id,
            models.Jornada.estado == models.EstadoJornada.COMPLETADA,
        ),
    ).group_by(
        models.Institucion.id,
        models.Institucion.nombre_lugar,
    ).order_by(models.Institucion.nombre_lugar).all()

    instituciones = []
    for registro in registros:
        metricas = {
            "jornadas_realizadas": registro.jornadas_realizadas,
            "pacientes_ninos": registro.pacientes_ninos,
            "pacientes_adultos": registro.pacientes_adultos,
            "acompanantes": registro.acompanantes,
            "personal_medico": registro.personal_medico,
            "personal_apoyo": registro.personal_apoyo,
        }
        metricas["personas_impactadas"] = sum(
            metricas[campo]
            for campo in (
                "pacientes_ninos",
                "pacientes_adultos",
                "acompanantes",
                "personal_medico",
                "personal_apoyo",
            )
        )
        instituciones.append({
            "institucion_id": registro.institucion_id,
            "nombre_institucion": registro.nombre_institucion,
            **metricas,
        })

    seleccionadas = [
        item for item in instituciones
        if institucion_id is None or item["institucion_id"] == institucion_id
    ]
    resumen = {
        campo: sum(item[campo] for item in seleccionadas)
        for campo in (
            "jornadas_realizadas",
            "pacientes_ninos",
            "pacientes_adultos",
            "acompanantes",
            "personal_medico",
            "personal_apoyo",
            "personas_impactadas",
        )
    }
    return {
        "institucion_id": institucion_id,
        "resumen": resumen,
        "instituciones": instituciones,
    }


@router.get("/jornadas/estadisticas")
def obtener_estadisticas_por_institucion(
    institucion_id: int | None = Query(None, ge=1),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general),
):
    return _obtener_estadisticas_por_institucion(institucion_id, db)


@router.get("/jornadas/estadisticas/excel")
def exportar_estadisticas_excel(
    institucion_id: int | None = Query(None, ge=1),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general),
):
    datos = _obtener_estadisticas_por_institucion(institucion_id, db)
    wb = openpyxl.Workbook()
    resumen_ws = wb.active
    resumen_ws.title = "Resumen"
    detalle_ws = wb.create_sheet("Por institución")

    encabezado_fill = openpyxl.styles.PatternFill(
        start_color="DC3545", end_color="DC3545", fill_type="solid"
    )
    encabezado_font = openpyxl.styles.Font(bold=True, color="FFFFFF")
    borde = openpyxl.styles.Border(
        bottom=openpyxl.styles.Side(style="thin", color="D3D3D3")
    )

    etiquetas = [
        ("Jornadas realizadas", "jornadas_realizadas"),
        ("Pacientes niños", "pacientes_ninos"),
        ("Pacientes adultos", "pacientes_adultos"),
        ("Acompañantes", "acompanantes"),
        ("Personal médico", "personal_medico"),
        ("Personal de apoyo", "personal_apoyo"),
        ("Personas impactadas", "personas_impactadas"),
    ]
    resumen_ws.append(["Métrica", "Total"])
    for etiqueta, campo in etiquetas:
        resumen_ws.append([etiqueta, datos["resumen"][campo]])

    for hoja in (resumen_ws, detalle_ws):
        for celda in hoja[1]:
            celda.fill = encabezado_fill
            celda.font = encabezado_font
            celda.border = borde

    detalle_ws.append([
        "Institución",
        "Jornadas realizadas",
        "Pacientes niños",
        "Pacientes adultos",
        "Acompañantes",
        "Personal médico",
        "Personal de apoyo",
        "Personas impactadas",
    ])
    for institucion in datos["instituciones"]:
        detalle_ws.append([
            institucion["nombre_institucion"],
            institucion["jornadas_realizadas"],
            institucion["pacientes_ninos"],
            institucion["pacientes_adultos"],
            institucion["acompanantes"],
            institucion["personal_medico"],
            institucion["personal_apoyo"],
            institucion["personas_impactadas"],
        ])
    for celda in detalle_ws[1]:
        celda.fill = encabezado_fill
        celda.font = encabezado_font
        celda.border = borde

    for hoja in (resumen_ws, detalle_ws):
        for columna in hoja.columns:
            letra = openpyxl.utils.get_column_letter(columna[0].column)
            ancho = max(len(str(celda.value or "")) for celda in columna)
            hoja.column_dimensions[letra].width = min(max(ancho + 2, 14), 32)

    archivo = io.BytesIO()
    wb.save(archivo)
    nombre = (
        f"estadisticas_institucion_{institucion_id}.xlsx"
        if institucion_id is not None
        else "estadisticas_por_institucion.xlsx"
    )
    return Response(
        content=archivo.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={nombre}"},
    )


@router.get("/jornadas/estadisticas/pdf")
def exportar_estadisticas_pdf(
    institucion_id: int | None = Query(None, ge=1),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general),
):
    datos = _obtener_estadisticas_por_institucion(institucion_id, db)
    lineas = [
        "ESTADISTICAS DE IMPACTO POR INSTITUCION - DOCTOR YASO",
        "=====================================================",
        "",
        "RESUMEN" + (
            f" - {next(item['nombre_institucion'] for item in datos['instituciones'] if item['institucion_id'] == institucion_id)}"
            if institucion_id is not None else " - Todas las instituciones"
        ),
    ]
    lineas.extend(
        f"{etiqueta}: {datos['resumen'][campo]}"
        for etiqueta, campo in (
            ("Jornadas realizadas", "jornadas_realizadas"),
            ("Pacientes ninos", "pacientes_ninos"),
            ("Pacientes adultos", "pacientes_adultos"),
            ("Acompanantes", "acompanantes"),
            ("Personal medico", "personal_medico"),
            ("Personal de apoyo", "personal_apoyo"),
            ("Personas impactadas", "personas_impactadas"),
        )
    )
    lineas.extend(["", "COMPARATIVO POR INSTITUCION", "---------------------------"])
    lineas.extend(
        f"{item['nombre_institucion']}: {item['jornadas_realizadas']} jornadas, "
        f"{item['personas_impactadas']} personas impactadas"
        for item in datos["instituciones"]
    )
    nombre = (
        f"estadisticas_institucion_{institucion_id}.pdf"
        if institucion_id is not None
        else "estadisticas_por_institucion.pdf"
    )
    return Response(
        content=_crear_pdf_reporte(lineas),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={nombre}"},
    )


def _crear_pdf_reporte(lineas: list[str]) -> bytes:
    lineas_envueltas = [
        fragmento
        for linea in lineas
        for fragmento in (textwrap.wrap(linea, width=100) or [""])
    ]
    paginas = [
        lineas_envueltas[inicio:inicio + 55]
        for inicio in range(0, len(lineas_envueltas), 55)
    ] or [[]]

    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    referencias_paginas = []
    for indice, lineas_pagina in enumerate(paginas):
        id_pagina = 4 + indice * 2
        id_contenido = id_pagina + 1
        referencias_paginas.append(f"{id_pagina} 0 R")
        objetos.append(
            (
                f"<< /Type /Page /Parent 2 0 R /Resources "
                f"<< /Font << /F1 3 0 R >> >> /MediaBox [0 0 612 792] "
                f"/Contents {id_contenido} 0 R >>"
            ).encode("ascii")
        )
        comandos = [b"BT", b"/F1 9 Tf", b"40 750 Td"]
        for numero, linea in enumerate(lineas_pagina):
            texto = linea.encode("latin-1", errors="replace")
            texto = texto.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
            if numero:
                comandos.append(b"0 -12 Td")
            comandos.append(b"(" + texto + b") Tj")
        comandos.append(b"ET")
        contenido = b"\n".join(comandos)
        objetos.append(
            b"<< /Length " + str(len(contenido)).encode("ascii") + b" >>\nstream\n"
            + contenido + b"\nendstream"
        )

    objetos[1] = (
        f"<< /Type /Pages /Kids [{' '.join(referencias_paginas)}] "
        f"/Count {len(paginas)} >>"
    ).encode("ascii")
    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    posiciones = [0]
    for indice, objeto in enumerate(objetos, start=1):
        posiciones.append(len(pdf))
        pdf.extend(f"{indice} 0 obj\n".encode("ascii"))
        pdf.extend(objeto)
        pdf.extend(b"\nendobj\n")

    inicio_xref = len(pdf)
    pdf.extend(f"xref\n0 {len(posiciones)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for posicion in posiciones[1:]:
        pdf.extend(f"{posicion:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        (
            f"trailer\n<< /Size {len(posiciones)} /Root 1 0 R >>\n"
            f"startxref\n{inicio_xref}\n%%EOF"
        ).encode("ascii")
    )
    return bytes(pdf)


def _historial_voluntario_para_exportar(
    db: Session,
    current_user: models.User,
) -> list[HistorialVoluntarioRecord]:
    return obtener_historial_voluntario(db, current_user)


@router.get("/voluntario/historial/excel")
def exportar_historial_voluntario_excel(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    historial = _historial_voluntario_para_exportar(db, current_user)
    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.title = "Mi historial"
    encabezados = ["Fecha", "Institución", "Rol", "Estatus"]
    hoja.append(encabezados)

    encabezado_fill = openpyxl.styles.PatternFill(
        start_color="DC3545",
        end_color="DC3545",
        fill_type="solid",
    )
    encabezado_font = openpyxl.styles.Font(color="FFFFFF", bold=True)
    for celda in hoja[1]:
        celda.fill = encabezado_fill
        celda.font = encabezado_font

    for jornada in historial:
        estado = jornada["estatus"]
        hoja.append([
            jornada["fecha_hora"].strftime("%d/%m/%Y %H:%M"),
            jornada["institucion"],
            jornada["rol"],
            estado.value if isinstance(estado, models.EstadoJornada) else str(estado),
        ])
    for columna in hoja.columns:
        letra = openpyxl.utils.get_column_letter(columna[0].column)
        ancho = max(len(str(celda.value or "")) for celda in columna)
        hoja.column_dimensions[letra].width = min(max(ancho + 2, 14), 40)

    archivo = io.BytesIO()
    libro.save(archivo)
    return Response(
        content=archivo.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=mi_historial_jornadas.xlsx"},
    )


@router.get("/voluntario/historial/pdf")
def exportar_historial_voluntario_pdf(
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user),
):
    historial = _historial_voluntario_para_exportar(db, current_user)
    lineas = [
        "MI HISTORIAL DE JORNADAS - DOCTOR YASO",
        "",
        "Fecha | Institución | Rol | Estatus",
        "-" * 90,
    ]
    for jornada in historial:
        estado = jornada["estatus"]
        estatus = estado.value if isinstance(estado, models.EstadoJornada) else str(estado)
        lineas.append(
            f"{jornada['fecha_hora']:%d/%m/%Y %H:%M} | "
            f"{jornada['institucion']} | {jornada['rol']} | {estatus}"
        )
    if not historial:
        lineas.append("No hay jornadas asistidas registradas.")
    return Response(
        content=_crear_pdf_reporte(lineas),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=mi_historial_jornadas.pdf"},
    )


def _autorizar_exportacion_jornada(
    jornada_id: int | None,
    db: Session,
    current_user: models.User,
) -> None:
    if current_user.role == models.UserRole.COORDINADOR_GENERAL:
        return
    if current_user.role != models.UserRole.VOLUNTARIO or jornada_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el pasillero asignado puede exportar el informe de una jornada.",
        )

    voluntario = db.query(models.Voluntario).filter(
        models.Voluntario.user_id == current_user.id,
        models.Voluntario.activo.is_(True),
        models.Voluntario.estatus_operativo == models.EstatusOperativo.ACTIVO,
    ).first()
    jornada = db.query(models.Jornada).filter(
        models.Jornada.id == jornada_id,
        models.Jornada.Pasillero_id == (voluntario.id if voluntario else None),
    ).first()
    if not jornada:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para exportar este informe.",
        )


def _obtener_asistentes_por_jornada(
    jornada_ids: list[int],
    db: Session,
) -> dict[int, list[models.Voluntario]]:
    if not jornada_ids:
        return {}
    registros = db.query(
        models.JornadaAsistencia.jornada_id,
        models.Voluntario,
    ).join(
        models.Voluntario,
        models.Voluntario.id == models.JornadaAsistencia.voluntario_id,
    ).filter(
        models.JornadaAsistencia.jornada_id.in_(jornada_ids),
        models.JornadaAsistencia.asistio.is_(True),
        models.JornadaAsistencia.asistencia_reportada.is_(True),
    ).order_by(
        models.JornadaAsistencia.jornada_id,
        models.Voluntario.apellido,
        models.Voluntario.nombre,
    ).all()
    asistentes: dict[int, list[models.Voluntario]] = {}
    for jornada_id, voluntario in registros:
        asistentes.setdefault(jornada_id, []).append(voluntario)
    return asistentes


def _nombre_pasillero_reporte(jornada: models.Jornada) -> str:
    def nombre_completo(*partes: str | None) -> str:
        return " ".join(
            parte.strip()
            for parte in partes
            if parte and parte.strip() and parte.strip().casefold() != "none"
        )

    nombre_guardado = nombre_completo(
        jornada.pasillero_nombre,
        jornada.pasillero_apellido,
    )
    if nombre_guardado:
        return nombre_guardado
    if jornada.coordinador_visita:
        nombre_voluntario = nombre_completo(
            jornada.coordinador_visita.nombre,
            jornada.coordinador_visita.apellido,
        )
        if nombre_voluntario:
            return nombre_voluntario
    if jornada.coordinador_pasillero:
        coordinador = jornada.coordinador_pasillero
        perfil_voluntario = coordinador.voluntario
        nombre_coordinador = nombre_completo(
            coordinador.nombre or (
                perfil_voluntario.nombre if perfil_voluntario else None
            ),
            coordinador.apellido or (
                perfil_voluntario.apellido if perfil_voluntario else None
            ),
        )
        if nombre_coordinador:
            return nombre_coordinador
        return coordinador.email
    return "No asignado"


@router.get("/jornadas/historico")
def consultar_historico_jornadas(
    year: int | None = Query(None, description="Filtrar opcionalmente por año"),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general)
):
    query = db.query(models.Jornada)
    if year:
        query = query.filter(extract('year', models.Jornada.fecha_hora) == year)
    
    jornadas = query.all()
    asistentes_por_jornada = _obtener_asistentes_por_jornada(
        [jornada.id for jornada in jornadas],
        db,
    )
    jornadas_con_detalles = []
    
    for j in jornadas:
        institucion = db.query(models.Institucion).filter(models.Institucion.id == j.lugar_id).first() if j.lugar_id else None
        nombre_lugar = institucion.nombre_lugar if institucion else "Sin institución asignada"
        
        pasillero_nombre = _nombre_pasillero_reporte(j)

        estado_str = j.estado.value if hasattr(j.estado, "value") else str(j.estado)
        estado_limpio = (
            "Completada"
            if estado_str.lower() in {"completada", "realizada"}
            else estado_str.capitalize()
        )

        jornadas_con_detalles.append({
            "id": j.id,
            "fecha_hora": j.fecha_hora,
            "lugar_id": j.lugar_id,
            "nombre_lugar": nombre_lugar,
            "pasillero": pasillero_nombre,
            "estado": estado_limpio,
            "pacientes_ninos": j.pacientes_ninos,
            "pacientes_adultos": j.pacientes_adultos,
            "acompanantes": j.acompanantes,
            "acompanantes_ninos": j.acompanantes_ninos,
            "acompanantes_adultos": j.acompanantes_adultos,
            "personal_medico": j.personal_medico,
            "personal_enfermeria": j.personal_enfermeria,
            "personal_apoyo": j.personal_apoyo,
            "personal_limpieza": j.personal_limpieza,
            "personal_seguridad": j.personal_seguridad,
            "pisos_visitados": j.pisos_visitados,
            "emergencia_registrada": j.emergencia_registrada,
            "observaciones": j.observaciones,
            "observaciones_volcada": j.observaciones_volcada,
            "asistentes_historicos": [
                {"nombre": asistente.nombre, "apellido": asistente.apellido}
                for asistente in j.asistentes_historicos
            ],
            "voluntarios_asistentes": [
                {
                    "nombre": voluntario.nombre,
                    "apellido": voluntario.apellido,
                    "cedula": voluntario.cedula,
                }
                for voluntario in asistentes_por_jornada.get(j.id, [])
            ],
        })
    
    return {
        "total": len(jornadas_con_detalles),
        "jornadas": jornadas_con_detalles
    }


@router.get("/jornadas/excel")
def exportar_reporte_excel(
    jornada_id: int | None = Query(None),
    year: int | None = Query(None),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user)
):
    _autorizar_exportacion_jornada(jornada_id, db, current_user)
    if not jornada_id and not year:
        raise HTTPException(status_code=400, detail="Debe seleccionar una jornada o un año.")
    if jornada_id and year:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Seleccione una jornada o un año, no ambos.",
        )
    
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Reporte de Jornadas"
    
    header_font = openpyxl.styles.Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_fill = openpyxl.styles.PatternFill(start_color="DC3545", end_color="DC3545", fill_type="solid") # Rojo Yaso
    header_alignment = openpyxl.styles.Alignment(horizontal="center", vertical="center")
    body_font = openpyxl.styles.Font(name="Calibri", size=11, color="000000", bold=False)
    
    thin_border = openpyxl.styles.Border(
        left=openpyxl.styles.Side(style="thin", color="D3D3D3"),
        right=openpyxl.styles.Side(style="thin", color="D3D3D3"),
        top=openpyxl.styles.Side(style="thin", color="D3D3D3"),
        bottom=openpyxl.styles.Side(style="thin", color="D3D3D3")
    )
    
    headers = [
        "ID Jornada", "Fecha y Hora", "Institución", "Pasillero", "Estado",
        "Pacientes Niños", "Pacientes Adultos", "Acompañantes Niños",
        "Acompañantes Adultos", "Acompañantes Total", "Personal Médico",
        "Enfermeras", "Personal de Limpieza", "Personal de Seguridad",
        "Personal de Apoyo", "Pisos Visitados", "Emergencia",
        "Observaciones de la visita", "Observaciones de la volcada",
    ]
    ws.append(headers)

    for col_num in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_num)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = thin_border
    
    query = db.query(models.Jornada)
    if jornada_id is not None:
        query = query.filter(models.Jornada.id == jornada_id)
    elif year:
        query = query.filter(extract('year', models.Jornada.fecha_hora) == year)
    
    jornadas = query.all()
    if jornada_id is not None and not jornadas:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Jornada no encontrada.",
        )
    asistentes_por_jornada = _obtener_asistentes_por_jornada(
        [jornada.id for jornada in jornadas],
        db,
    )
    
    for row_idx, j in enumerate(jornadas, start=2):
        institucion = db.query(models.Institucion).filter(models.Institucion.id == j.lugar_id).first() if j.lugar_id else None
        nombre_lugar = institucion.nombre_lugar if institucion else "Sin institución"
        
        pasillero_nombre = _nombre_pasillero_reporte(j)
        
        estado_str = j.estado.value if hasattr(j.estado, "value") else str(j.estado)
        estado_limpio = (
            "Completada"
            if estado_str.lower() in {"completada", "realizada"}
            else estado_str.capitalize()
        )
        
        pisos = j.pisos_visitados or "N/A"
        emergencia = j.emergencia_registrada or "Ninguna"
        observaciones = j.observaciones or "N/A"
        observaciones_volcada = j.observaciones_volcada or "N/A"

        row_data = [
            j.id, str(j.fecha_hora), nombre_lugar, pasillero_nombre, estado_limpio,
            j.pacientes_ninos, j.pacientes_adultos, j.acompanantes_ninos,
            j.acompanantes_adultos, j.acompanantes, j.personal_medico,
            j.personal_enfermeria, j.personal_limpieza, j.personal_seguridad,
            j.personal_apoyo, pisos, emergencia, observaciones, observaciones_volcada,
        ]
        ws.append(row_data)
        
        for col_num in range(1, len(row_data) + 1):
            cell = ws.cell(row=row_idx, column=col_num)
            cell.font = body_font
            cell.border = thin_border
            if col_num == 1 or 5 <= col_num <= 15:
                cell.alignment = openpyxl.styles.Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = openpyxl.styles.Alignment(horizontal="left", vertical="center")

    for col in ws.columns:
        max_len = 0
        col_letter = openpyxl.utils.get_column_letter(col[0].column)
        for cell in col:
            if cell.value:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = max(max_len + 3, 14)

    asistentes_ws = wb.create_sheet("Voluntarios asistentes")
    asistentes_ws.append([
        "ID Jornada",
        "Nombre y Apellido",
        "Cédula",
        "Nombre Clown",
    ])
    for jornada in jornadas:
        nombres_registrados = set()
        for asistente in jornada.asistentes_historicos:
            nombre_completo = f"{asistente.nombre} {asistente.apellido}"
            nombres_registrados.add(nombre_completo.casefold())
            asistentes_ws.append([jornada.id, nombre_completo, "", ""])
        for voluntario in asistentes_por_jornada.get(jornada.id, []):
            nombre_completo = f"{voluntario.nombre} {voluntario.apellido}"
            if nombre_completo.casefold() not in nombres_registrados:
                asistentes_ws.append([
                    jornada.id,
                    nombre_completo,
                    voluntario.cedula,
                    voluntario.stage_name or "N/A",
                ])
    for celda in asistentes_ws[1]:
        celda.font = header_font
        celda.fill = header_fill
        celda.alignment = header_alignment
        celda.border = thin_border
    for col in asistentes_ws.columns:
        col_letter = openpyxl.utils.get_column_letter(col[0].column)
        max_len = max(len(str(celda.value or "")) for celda in col)
        asistentes_ws.column_dimensions[col_letter].width = max(max_len + 3, 14)

    excel_file = io.BytesIO()
    wb.save(excel_file)
    excel_file.seek(0)

    filename = f"reporte_jornada_{jornada_id}.xlsx" if jornada_id else f"reporte_jornadas_{year}.xlsx"

    return Response(
        content=excel_file.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/jornadas/pdf")
def exportar_reporte_pdf(
    jornada_id: int | None = Query(None),
    year: int | None = Query(None),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.get_current_user)
):
    _autorizar_exportacion_jornada(jornada_id, db, current_user)
    if not jornada_id and not year:
        raise HTTPException(status_code=400, detail="Debe seleccionar una jornada o un año.")
    if jornada_id and year:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Seleccione una jornada o un año, no ambos.",
        )
    
    query = db.query(models.Jornada)
    if jornada_id is not None:
        query = query.filter(models.Jornada.id == jornada_id)
    elif year:
        query = query.filter(extract('year', models.Jornada.fecha_hora) == year)
    
    jornadas = query.all()
    if jornada_id is not None and not jornadas:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Jornada no encontrada.",
        )
    asistentes_por_jornada = _obtener_asistentes_por_jornada(
        [jornada.id for jornada in jornadas],
        db,
    )
    
    lineas_pdf = ["REPORTE DETALLADO DE JORNADAS - DOCTOR YASO", "=================================================="]
    for j in jornadas:
        institucion = db.query(models.Institucion).filter(models.Institucion.id == j.lugar_id).first() if j.lugar_id else None
        nombre_lugar = institucion.nombre_lugar if institucion else "Sin institución"
        
        pasillero_nombre = _nombre_pasillero_reporte(j)
        
        estado_str = j.estado.value if hasattr(j.estado, "value") else str(j.estado)
        estado_limpio = (
            "Completada"
            if estado_str.lower() in {"completada", "realizada"}
            else estado_str.capitalize()
        )
        
        pisos = j.pisos_visitados or "N/A"
        emergencia = j.emergencia_registrada or "Ninguna"
        observaciones = j.observaciones or "N/A"
        observaciones_volcada = j.observaciones_volcada or "N/A"

        lineas_pdf.append(f"ID Jornada: #{j.id} | Fecha: {j.fecha_hora}")
        lineas_pdf.append(f"Institucion: {nombre_lugar} | Pasillero: {pasillero_nombre}")
        lineas_pdf.append(f"Estado: {estado_limpio}")
        lineas_pdf.append(
            f"Pacientes (Ninos/Adultos): {j.pacientes_ninos} / {j.pacientes_adultos}"
        )
        lineas_pdf.append(
            "Acompanantes (Ninos/Adultos/Total): "
            f"{j.acompanantes_ninos} / {j.acompanantes_adultos} / {j.acompanantes}"
        )
        lineas_pdf.append(
            "Personal (Medico/Enfermeria/Limpieza/Seguridad/Apoyo): "
            f"{j.personal_medico} / {j.personal_enfermeria} / "
            f"{j.personal_limpieza} / {j.personal_seguridad} / {j.personal_apoyo}"
        )
        lineas_pdf.append(f"Pisos Visitados: {pisos} | Emergencias: {emergencia}")
        lineas_pdf.append(f"Observaciones: {observaciones}")
        lineas_pdf.append(f"Observaciones de la volcada: {observaciones_volcada}")
        lineas_pdf.append("Voluntarios asistentes:")
        asistentes = asistentes_por_jornada.get(j.id, [])
        nombres_registrados = set()
        for asistente in j.asistentes_historicos:
            nombre_completo = f"{asistente.nombre} {asistente.apellido}"
            nombres_registrados.add(nombre_completo.casefold())
            lineas_pdf.append(f"- {nombre_completo}")
        for voluntario in asistentes:
            nombre_completo = f"{voluntario.nombre} {voluntario.apellido}"
            if nombre_completo.casefold() not in nombres_registrados:
                nombres_registrados.add(nombre_completo.casefold())
                lineas_pdf.append(
                    f"- {nombre_completo} | Cédula: {voluntario.cedula} | "
                    f"Nombre artístico: {voluntario.stage_name or 'N/A'}"
                )
        if not nombres_registrados:
            lineas_pdf.append("- No hay voluntarios registrados como asistentes.")
        lineas_pdf.append("-" * 50)

    filename = f"reporte_jornada_{jornada_id}.pdf" if jornada_id else f"reporte_jornadas_{year}.pdf"

    return Response(
        content=_crear_pdf_reporte(lineas_pdf),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )