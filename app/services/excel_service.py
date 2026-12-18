"""Excel (XLSX) template generation and validation service using OpenPyXL."""

from dataclasses import dataclass
from io import BytesIO
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from app.core.exceptions import AppError
from app.core.text import normalize_search_text, normalize_whitespace


REQUIRED_HEADERS = [
    "Nombres completos",
    "Cargo Empleado",
    "Área",
    "Departamento",
    "Ciudad Donde Labora",
]
OPTIONAL_ESTADO_HEADER = "Estado"
VALID_ESTADOS = {"ACTIVO", "INACTIVO"}


@dataclass
class ParsedCollaboratorRow:
    fila: int
    nombre_completo: str
    nombre_normalizado: str
    cargo: str
    area: str
    departamento: str
    ciudad: str
    activo: bool
    estado_texto: str


@dataclass
class ExcelParseIssue:
    fila: int
    nombre_completo: str
    tipo: str  # "error" | "duplicado"
    mensaje: str


@dataclass
class ExcelParseResult:
    total_filas: int
    valid_rows: list[ParsedCollaboratorRow]
    issues: list[ExcelParseIssue]
    invalid_count: int
    duplicate_count: int


def _cell_to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return str(value)
    return normalize_whitespace(str(value))


def build_collaborators_template_xlsx() -> bytes:
    """Generate an empty XLSX template matching the official 5-column structure."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Colaboradores"

    header_fill = PatternFill(start_color="00549F", end_color="00549F", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

    for col_idx, header in enumerate(REQUIRED_HEADERS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    widths = [38, 34, 34, 44, 24]
    for idx, w in enumerate(widths, start=1):
        col_letter = ws.cell(row=1, column=idx).column_letter
        ws.column_dimensions[col_letter].width = w

    ws.freeze_panes = "A2"

    # Instructions sheet
    ws_inst = wb.create_sheet(title="Instrucciones")
    instructions = [
        ("Columna", "Descripción y reglas"),
        ("Nombres completos", "Obligatorio. Nombres y apellidos completos del colaborador."),
        ("Cargo Empleado", "Obligatorio. Cargo actual del colaborador en Asisfarma."),
        ("Área", "Obligatorio. Área o sede específica (ej. FINANCIERA, TECNOLOGIA, BOGOTA IPS 104-48)."),
        ("Departamento", "Obligatorio. Departamento o macroproceso corporativo."),
        ("Ciudad Donde Labora", "Obligatorio. Ciudad o sede donde labora (ej. BOGOTA, D.C., MEDELLIN, Cali)."),
        ("Estado (Opcional)", "Si deseas inactivar colaboradores, puedes agregar una 6ta columna llamada 'Estado' con valores ACTIVO o INACTIVO. Si se omite, todo registro se importa como ACTIVO."),
        ("Notas", "No modifique los encabezados ni el orden de las 5 columnas principales."),
    ]
    for row_idx, (k, v) in enumerate(instructions, start=1):
        c1 = ws_inst.cell(row=row_idx, column=1, value=k)
        c2 = ws_inst.cell(row=row_idx, column=2, value=v)
        if row_idx == 1:
            c1.font = header_font
            c1.fill = header_fill
            c2.font = header_font
            c2.fill = header_fill
        else:
            c1.font = Font(bold=True)
    ws_inst.column_dimensions["A"].width = 24
    ws_inst.column_dimensions["B"].width = 95

    output = BytesIO()
    wb.save(output)
    return output.getvalue()


def parse_and_validate_excel(file_bytes: bytes) -> ExcelParseResult:
    """Parse and validate an uploaded XLSX file in memory without mutating the database."""
    try:
        wb = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
    except Exception as exc:
        raise AppError("El archivo Excel no es válido o está corrupto. Verifica que sea formato .xlsx.") from exc

    try:
        ws = wb["Colaboradores"] if "Colaboradores" in wb.sheetnames else wb.active
        rows_iter = ws.iter_rows(values_only=True)
        try:
            raw_headers = next(rows_iter)
        except StopIteration as exc:
            raise AppError("El archivo Excel está vacío.") from exc

        headers = [_cell_to_text(h) for h in raw_headers[: len(REQUIRED_HEADERS)]]
        if headers != REQUIRED_HEADERS:
            raise AppError(
                f"Encabezados incorrectos. Se esperaban exactamente: {', '.join(REQUIRED_HEADERS)}."
            )

        has_estado_col = (
            len(raw_headers) > len(REQUIRED_HEADERS)
            and _cell_to_text(raw_headers[len(REQUIRED_HEADERS)]).lower() == OPTIONAL_ESTADO_HEADER.lower()
        )

        valid_rows: list[ParsedCollaboratorRow] = []
        issues: list[ExcelParseIssue] = []
        seen_names: dict[str, int] = {}
        invalid_count = 0
        duplicate_count = 0
        total_filas = 0

        for row_num, raw_row in enumerate(rows_iter, start=2):
            need_cols = 6 if has_estado_col else 5
            padded = list(raw_row[:need_cols]) + [None] * max(0, need_cols - len(raw_row))
            values = [_cell_to_text(v) for v in padded]
            if all(v == "" for v in values):
                continue

            total_filas += 1
            nombre_completo, cargo, area, departamento, ciudad = values[:5]
            estado_raw = values[5].upper() if has_estado_col and values[5] else "ACTIVO"

            row_errors: list[str] = []
            if not nombre_completo:
                row_errors.append("Nombres completos es obligatorio")
            if not cargo:
                row_errors.append("Cargo Empleado es obligatorio")
            if not area:
                row_errors.append("Área es obligatorio")
            if not departamento:
                row_errors.append("Departamento es obligatorio")
            if not ciudad:
                row_errors.append("Ciudad Donde Labora es obligatorio")
            if estado_raw not in VALID_ESTADOS:
                row_errors.append("Estado debe ser ACTIVO o INACTIVO")

            if row_errors:
                invalid_count += 1
                issues.append(
                    ExcelParseIssue(
                        fila=row_num,
                        nombre_completo=nombre_completo or "(vacío)",
                        tipo="error",
                        mensaje="; ".join(row_errors),
                    )
                )
                continue

            nombre_norm = normalize_search_text(nombre_completo)
            if nombre_norm in seen_names:
                duplicate_count += 1
                issues.append(
                    ExcelParseIssue(
                        fila=row_num,
                        nombre_completo=nombre_completo,
                        tipo="duplicado",
                        mensaje=f"Colaborador duplicado en el archivo (ya apareció en la fila {seen_names[nombre_norm]}).",
                    )
                )
                continue

            seen_names[nombre_norm] = row_num
            valid_rows.append(
                ParsedCollaboratorRow(
                    fila=row_num,
                    nombre_completo=nombre_completo,
                    nombre_normalizado=nombre_norm,
                    cargo=cargo,
                    area=area,
                    departamento=departamento,
                    ciudad=ciudad,
                    activo=(estado_raw == "ACTIVO"),
                    estado_texto=estado_raw,
                )
            )

        if total_filas == 0:
            raise AppError("El archivo Excel no contiene registros de colaboradores.")

        return ExcelParseResult(
            total_filas=total_filas,
            valid_rows=valid_rows,
            issues=issues,
            invalid_count=invalid_count,
            duplicate_count=duplicate_count,
        )
    finally:
        wb.close()


def _style_excel_sheet(ws, headers: list[str], widths: list[int]) -> None:
    header_fill = PatternFill(start_color="00549F", end_color="00549F", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for idx, width in enumerate(widths, start=1):
        col_letter = ws.cell(row=1, column=idx).column_letter
        ws.column_dimensions[col_letter].width = width
    ws.freeze_panes = "A2"


def build_missing_participants_xlsx(rows: list[tuple[str, str, str, str, str]]) -> bytes:
    """Build an Excel workbook listing active collaborators with 0 postulaciones sent."""
    wb = Workbook()
    ws = wb.active
    ws.title = "FaltanPorParticipar"

    headers = ["Nombres completos", "Cargo Empleado", "Área", "Departamento", "Ciudad Donde Labora"]
    ws.append(headers)
    _style_excel_sheet(ws, headers, [36, 28, 24, 28, 24])

    for row in rows:
        ws.append(list(row))

    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def build_identidad_excel(rows: list[tuple[str, str, str, str, str, str, str, str, str]]) -> bytes:
    """Build an Excel workbook listing all Identidad AsisFarma institutional slogan submissions."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Identidad AsisFarma"

    headers = ["Código", "Fecha", "Colaborador", "Cargo", "Área", "Departamento", "Ciudad", "Consigna", "Inspiración"]
    ws.append(headers)
    _style_excel_sheet(ws, headers, [14, 20, 32, 26, 24, 26, 20, 50, 60])

    for row in rows:
        ws.append(list(row))

    for row_cells in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=8, max_col=9):
        for cell in row_cells:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def build_postulaciones_excel(
    postulaciones_rows: list[tuple[str, str, str, str, str, str]],
    ranking_rows: list[tuple[int, str, str, str, str, int]],
) -> bytes:
    """Build a 2-sheet Excel workbook: Postulaciones detail + Resumen Podio (Top 3 with ties)."""
    wb = Workbook()

    # Sheet 1: Postulaciones (exact 6 requested columns)
    ws_det = wb.active
    ws_det.title = "Postulaciones"
    det_headers = ["Postulante", "Nominado", "Área (Nom.)", "Ciudad (Nom.)", "Agradecimiento", "Gracias a ti"]
    ws_det.append(det_headers)
    _style_excel_sheet(ws_det, det_headers, [30, 30, 26, 20, 55, 45])
    for row in postulaciones_rows:
        ws_det.append(list(row))
    for row_cells in ws_det.iter_rows(min_row=2, max_row=ws_det.max_row, min_col=5, max_col=6):
        for cell in row_cells:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    # Sheet 2: Resumen Podio (1°, 2°, 3° lugar including ties)
    ws_pod = wb.create_sheet(title="Resumen Podio")
    pod_headers = ["Puesto", "Nombre completo", "Cargo", "Departamento", "Ciudad", "Total postulaciones"]
    ws_pod.append(pod_headers)
    _style_excel_sheet(ws_pod, pod_headers, [14, 34, 28, 28, 20, 20])
    for puesto, nombre, cargo, depto, ciudad, total in ranking_rows:
        ws_pod.append([f"{puesto}° Lugar", nombre, cargo, depto, ciudad, total])

    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def build_identidad_excel(rows: list[tuple[str, str, str, str, str, str, str, str, str]]) -> bytes:
    """Build an Excel workbook listing all Identidad AsisFarma institutional slogan submissions."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Identidad AsisFarma"

    headers = ["Código", "Fecha", "Colaborador", "Cargo", "Área", "Departamento", "Ciudad", "Consigna", "Inspiración"]
    ws.append(headers)
    _style_excel_sheet(ws, headers, [14, 20, 32, 26, 24, 26, 20, 50, 60])

    for row in rows:
        ws.append(list(row))

    for row_cells in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=8, max_col=9):
        for cell in row_cells:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()
