import io
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session
from sqlalchemy import extract
from app import database, dependencies, models
import openpyxl

router = APIRouter(prefix="/api/reportes", tags=["Reportes"])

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
    jornadas_con_detalles = []
    
    for j in jornadas:
        institucion = db.query(models.Institucion).filter(models.Institucion.id == j.lugar_id).first() if j.lugar_id else None
        nombre_lugar = institucion.nombre_lugar if institucion else "Sin institución asignada"
        
        pasillero_nombre = "No asignado"
        if hasattr(j, "pasillero") and j.pasillero:
            pasillero_nombre = f"{j.pasillero.nombre} {j.pasillero.apellido}"
        elif hasattr(j, "pasillero_id") and j.pasillero_id:
            vol = db.query(models.Voluntario).filter(models.Voluntario.id == j.pasillero_id).first()
            if vol:
                pasillero_nombre = f"{vol.nombre} {vol.apellido}"

        estado_str = j.estado.value if hasattr(j.estado, "value") else str(j.estado)
        if "COMPLETADA" in estado_str.upper():
            estado_limpio = "Completada"
        else:
            estado_limpio = estado_str.capitalize()

        jornadas_con_detalles.append({
            "id": j.id,
            "fecha_hora": j.fecha_hora,
            "lugar_id": j.lugar_id,
            "nombre_lugar": nombre_lugar,
            "pasillero": pasillero_nombre,
            "estado": estado_limpio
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
    current_user: models.User = Depends(dependencies.require_coordinador_general)
):
    if not jornada_id and not year:
        raise HTTPException(status_code=400, detail="Debe seleccionar una jornada o un año.")
    
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Reporte de Jornadas"
    
    header_font = openpyxl.styles.Font(name="Calibri", size=11, bold=True, color="000000")
    header_alignment = openpyxl.styles.Alignment(horizontal="center", vertical="center")
    body_font = openpyxl.styles.Font(name="Calibri", size=11, color="000000", bold=False)
    
    thin_border = openpyxl.styles.Border(
        left=openpyxl.styles.Side(style="thin", color="D3D3D3"),
        right=openpyxl.styles.Side(style="thin", color="D3D3D3"),
        top=openpyxl.styles.Side(style="thin", color="D3D3D3"),
        bottom=openpyxl.styles.Side(style="thin", color="D3D3D3")
    )
    
    headers = ["ID Jornada", "Fecha y Hora", "Institución", "Pasillero", "Estado"]
    ws.append(headers)
    
    for col_num in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_num)
        cell.font = header_font
        cell.alignment = header_alignment
        cell.border = thin_border
    
    query = db.query(models.Jornada)
    if jornada_id:
        query = query.filter(models.Jornada.id == jornada_id)
    if year:
        query = query.filter(extract('year', models.Jornada.fecha_hora) == year)
    
    jornadas = query.all()
    
    for row_idx, j in enumerate(jornadas, start=2):
        institucion = db.query(models.Institucion).filter(models.Institucion.id == j.lugar_id).first() if j.lugar_id else None
        nombre_lugar = institucion.nombre_lugar if institucion else "Sin institución"
        
        pasillero_nombre = "No asignado"
        if hasattr(j, "pasillero") and j.pasillero:
            pasillero_nombre = f"{j.pasillero.nombre} {j.pasillero.apellido}"
        elif hasattr(j, "pasillero_id") and j.pasillero_id:
            vol = db.query(models.Voluntario).filter(models.Voluntario.id == j.pasillero_id).first()
            if vol:
                pasillero_nombre = f"{vol.nombre} {vol.apellido}"
        
        estado_str = j.estado.value if hasattr(j.estado, "value") else str(j.estado)
        estado_limpio = "Completada" if "COMPLETADA" in estado_str.upper() else estado_str.capitalize()
        
        row_data = [j.id, str(j.fecha_hora), nombre_lugar, pasillero_nombre, estado_limpio]
        ws.append(row_data)
        
        for col_num in range(1, len(row_data) + 1):
            cell = ws.cell(row=row_idx, column=col_num)
            cell.font = body_font
            cell.border = thin_border
            if col_num in [1, 5]:
                cell.alignment = openpyxl.styles.Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = openpyxl.styles.Alignment(horizontal="left", vertical="center")

    for col in ws.columns:
        max_len = 0
        col_letter = openpyxl.utils.get_column_letter(col[0].column)
        for cell in col:
            if cell.value:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = max(max_len + 5, 16)

    excel_file = io.BytesIO()
    wb.save(excel_file)
    excel_file.seek(0)
    
    return Response(
        content=excel_file.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=reporte_jornadas.xlsx"}
    )


@router.get("/jornadas/pdf")
def exportar_reporte_pdf(
    jornada_id: int | None = Query(None),
    year: int | None = Query(None),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(dependencies.require_coordinador_general)
):
    if not jornada_id and not year:
        raise HTTPException(status_code=400, detail="Debe seleccionar una jornada o un año.")
    
    # Consultamos los datos para estructurar un reporte PDF limpio y funcional en texto nativo
    query = db.query(models.Jornada)
    if jornada_id:
        query = query.filter(models.Jornada.id == jornada_id)
    if year:
        query = query.filter(extract('year', models.Jornada.fecha_hora) == year)
    
    jornadas = query.all()
    
    lineas_pdf = ["REPORTE OFICIAL DE JORNADAS - DOCTOR YASO", "--------------------------------------------------"]
    for j in jornadas:
        institucion = db.query(models.Institucion).filter(models.Institucion.id == j.lugar_id).first() if j.lugar_id else None
        nombre_lugar = institucion.nombre_lugar if institucion else "Sin institución"
        
        pasillero_nombre = "No asignado"
        if hasattr(j, "pasillero") and j.pasillero:
            pasillero_nombre = f"{j.pasillero.nombre} {j.pasillero.apellido}"
        elif hasattr(j, "pasillero_id") and j.pasillero_id:
            vol = db.query(models.Voluntario).filter(models.Voluntario.id == j.pasillero_id).first()
            if vol:
                pasillero_nombre = f"{vol.nombre} {vol.apellido}"
        
        estado_str = j.estado.value if hasattr(j.estado, "value") else str(j.estado)
        estado_limpio = "Completada" if "COMPLETADA" in estado_str.upper() else estado_str.capitalize()
        
        lineas_pdf.append(f"ID: #{j.id} | Fecha: {j.fecha_hora}")
        lineas_pdf.append(f"Institucion: {nombre_lugar} | Pasillero: {pasillero_nombre} | Estado: {estado_limpio}")
        lineas_pdf.append("-" * 50)

    texto_reporte = "\n".join(lineas_pdf)
    
    # Estructura PDF estándar segura y compatible con visores
    pdf_contenido = f"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> /MediaBox [0 0 612 792] /Contents 5 0 R >>
endobj
4 0 obj
<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>
endobj
5 0 obj
<< /Length {len(texto_reporte) + 50} >>
stream
BT
/F1 10 Tf
50 740 Td
({texto_reporte.replace(chr(10), ') Tj 0 -15 Td (')}) Tj
ET
endstream
endobj
xref
0 6
0000000000 65535 f 
0000000009 0 n 
0000000058 0 n 
0000000108 0 n 
0000000215 0 n 
0000000274 0 n 
trailer
<< /Size 6 /Root 1 0 R >>
startxref
420
%%EOF"""

    return Response(
        content=pdf_contenido.encode("latin-1"),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=reporte_jornadas.pdf"}
    )