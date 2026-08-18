"""Generación del reporte PDF de análisis para SIG-LOG."""

from __future__ import annotations

import base64
from datetime import datetime
from io import BytesIO
from numbers import Integral, Real
from typing import Any
from xml.sax.saxutils import escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from siglog.charts import (
    chart_confusion_matrix,
    chart_delayed_routes,
    chart_deliveries_by_hour,
    chart_deliveries_by_month,
    chart_delay_causes,
    chart_elbow,
    chart_linear_regression,
    chart_pca_clusters,
    chart_routes,
    chart_silhouette,
    chart_vehicle_costs,
)
from siglog.text_utils import accent_text


PRIMARY = colors.HexColor("#1f77b4")
TEXT = colors.HexColor("#172033")
MUTED = colors.HexColor("#667085")
LIGHT = colors.HexColor("#eef4fb")
LINE = colors.HexColor("#dde4ee")


HEADER_LABELS = {
    "ruta_id": "ID ruta",
    "ruta": "Ruta",
    "envios": "Envíos",
    "retraso_promedio_min": "Retraso prom. min",
    "operador_id": "ID operador",
    "nombre_operador": "Operador",
    "retrasos": "Retrasos",
    "vehiculo_id": "ID vehículo",
    "litros": "Litros",
    "costo": "Costo",
    "costo_total": "Costo total",
    "rendimiento_promedio": "Rendimiento prom.",
    "mantenimiento_id": "ID mantenimiento",
    "fecha": "Fecha",
    "tipo_mantenimiento": "Tipo",
    "requiere_atencion": "Requiere atención",
    "estado": "Estado",
    "columna": "Columna",
    "tipo_dato": "Tipo de dato",
    "nulos": "Nulos",
    "valores_unicos": "Valores únicos",
    "variable": "Variable",
    "coeficiente": "Coeficiente",
    "cluster": "Cluster",
    "rutas": "Rutas",
    "envios_totales": "Envíos totales",
    "distancia_promedio_km": "Distancia prom. km",
    "tasa_retraso_promedio_%": "Tasa retraso prom. %",
    "carga_promedio_kg": "Carga prom. kg",
    "litros_promedio": "Litros prom.",
    "costo_promedio": "Costo prom.",
}


def _styles() -> dict[str, ParagraphStyle]:
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="CoverTitle",
            parent=styles["Title"],
            fontSize=25,
            leading=31,
            textColor=colors.HexColor("#0b1f3a"),
            spaceAfter=14,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionTitle",
            parent=styles["Heading2"],
            fontSize=15,
            leading=19,
            textColor=PRIMARY,
            spaceBefore=10,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SubTitle",
            parent=styles["Heading3"],
            fontSize=12,
            leading=15,
            textColor=TEXT,
            spaceBefore=8,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Body",
            parent=styles["BodyText"],
            fontSize=9.5,
            leading=13,
            textColor=TEXT,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Small",
            parent=styles["BodyText"],
            fontSize=8.2,
            leading=11,
            textColor=MUTED,
        )
    )
    return styles


def _text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(value, bool):
        return "Sí" if value else "No"
    if isinstance(value, (datetime, pd.Timestamp)):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, Integral):
        return f"{int(value):,}"
    if isinstance(value, Real):
        return f"{float(value):,.2f}"
    if isinstance(value, str):
        return accent_text(value)
    return str(value)


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text), style)


def _table(headers: list[str], rows: list[list[Any]], width: float, font_size: float = 7.4) -> Table:
    data = [[_p(str(header), _table_header_style(font_size)) for header in headers]]
    for row in rows:
        data.append([_p(_text(value), _table_cell_style(font_size)) for value in row])

    col_width = width / max(len(headers), 1)
    table = Table(data, colWidths=[col_width] * len(headers), repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
                ("TEXTCOLOR", (0, 0), (-1, 0), TEXT),
                ("GRID", (0, 0), (-1, -1), 0.35, LINE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _table_header_style(font_size: float) -> ParagraphStyle:
    return ParagraphStyle(
        name=f"TableHeader{font_size}",
        fontName="Helvetica-Bold",
        fontSize=font_size,
        leading=font_size + 2,
        textColor=TEXT,
    )


def _table_cell_style(font_size: float) -> ParagraphStyle:
    return ParagraphStyle(
        name=f"TableCell{font_size}",
        fontName="Helvetica",
        fontSize=font_size,
        leading=font_size + 2,
        textColor=TEXT,
    )


def _metric_rows(metrics: dict[str, Any]) -> list[list[str]]:
    return [[label.replace("_", " ").title(), _text(value)] for label, value in metrics.items()]


def _dataframe_rows(df: pd.DataFrame, columns: list[str], max_rows: int = 8) -> tuple[list[str], list[list[Any]]]:
    if df is None or df.empty:
        return [], []
    available = [column for column in columns if column in df.columns]
    if not available:
        return [], []
    headers = [HEADER_LABELS.get(column, column) for column in available]
    rows = df.head(max_rows)[available].values.tolist()
    return headers, rows


def _image_from_base64(encoded: str | None, width: float) -> Image | None:
    if not encoded:
        return None
    stream = BytesIO(base64.b64decode(encoded))
    image = Image(stream)
    ratio = width / image.drawWidth
    image.drawWidth = width
    image.drawHeight = image.drawHeight * ratio
    return image


def _append_table(story: list[Any], title: str, df: pd.DataFrame, columns: list[str], styles: dict[str, ParagraphStyle], width: float) -> None:
    headers, rows = _dataframe_rows(df, columns)
    story.append(_p(title, styles["SubTitle"]))
    if not rows:
        story.append(_p("No hay datos suficientes para esta tabla.", styles["Body"]))
    else:
        story.append(_table(headers, rows, width))
    story.append(Spacer(1, 0.12 * inch))


def _append_chart(
    story: list[Any],
    title: str,
    description: str,
    encoded: str | None,
    styles: dict[str, ParagraphStyle],
    width: float,
) -> None:
    story.append(_p(title, styles["SubTitle"]))
    image = _image_from_base64(encoded, width)
    if image:
        story.append(image)
    story.append(_p(description, styles["Small"]))
    story.append(Spacer(1, 0.12 * inch))


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(doc.leftMargin, 0.35 * inch, "SIG-LOG - Reporte de análisis logístico")
    canvas.drawRightString(doc.pagesize[0] - doc.rightMargin, 0.35 * inch, f"Página {doc.page}")
    canvas.restoreState()


def build_report_pdf(report: dict[str, Any], user: dict[str, Any] | None = None) -> BytesIO:
    """Construye un PDF descargable con KPIs, gráficas, modelos y tablas."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
        title="Reporte SIG-LOG",
        author="SIG-LOG",
    )
    styles = _styles()
    story: list[Any] = []
    available_width = letter[0] - doc.leftMargin - doc.rightMargin
    chart_width = available_width * 0.88
    data = report.get("pdf_data", {})
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    story.append(_p("Actividad final", styles["Small"]))
    story.append(_p("SIG-LOG: Sistema Integral de Gestión Logística", styles["CoverTitle"]))
    story.append(
        _p(
            "Reporte exportado desde el módulo de Reportes y análisis. Con los datos mas recientes.",
            styles["Body"],
        )
    )
    story.append(Spacer(1, 0.1 * inch))
    story.append(_table(["Dato", "Valor"], [["Fecha de exportación", generated_at], ["Usuario", (user or {}).get("nombre", "No identificado")], ["Rol", (user or {}).get("rol_label", "")]], available_width))
    story.append(Spacer(1, 0.18 * inch))
    story.append(_p("Resumen ejecutivo", styles["SectionTitle"]))
    story.append(_table(["Indicador", "Valor"], _metric_rows(report.get("kpis", {})), available_width * 0.62))
    story.append(Spacer(1, 0.16 * inch))
    story.append(_p("Datos actuales en MongoDB", styles["SectionTitle"]))
    story.append(_table(["Colección", "Documentos"], [[label, value] for label, value in report.get("collection_counts", {}).items()], available_width * 0.62))

    story.append(PageBreak())
    story.append(_p("1. Preparación de datos", styles["SectionTitle"]))
    story.append(
        _p(
            "El proceso ETL extrae las colecciones de MongoDB, las convierte a DataFrames, limpia campos de fecha y números, y une entregas con clientes, vehículos, operadores, rutas y combustible. Con ese DataFrame se calculan KPIs, gráficas y modelos predictivos.",
            styles["Body"],
        )
    )
    shape = report.get("db_shape", (0, 0))
    story.append(_table(["Elemento", "Resultado"], [["Filas del DataFrame", shape[0]], ["Columnas del DataFrame", shape[1]]], available_width * 0.52))
    _append_table(story, "Variables principales del DataFrame", data.get("profile", pd.DataFrame()), ["columna", "tipo_dato", "nulos", "valores_unicos"], styles, available_width)

    story.append(_p("2. Gráficas operativas", styles["SectionTitle"]))
    _append_chart(
        story,
        "Demanda mensual de servicios",
        "Eje X: mes analizado. Eje Y: entregas registradas. Cada punto representa el total de servicios del mes y permite detectar meses de mayor demanda.",
        chart_deliveries_by_month(data.get("meses", pd.DataFrame())),
        styles,
        chart_width,
    )
    _append_chart(
        story,
        "Horarios de mayor saturación",
        "Eje X: hora de salida en formato 24 horas. Eje Y: entregas registradas. Los picos muestran los horarios donde se concentra más operación.",
        chart_deliveries_by_hour(data.get("horas", pd.DataFrame())),
        styles,
        chart_width,
    )
    _append_chart(
        story,
        "Rutas más utilizadas",
        "Cada barra representa una ruta origen-destino. El largo indica número de envíos, por eso ayuda a identificar las rutas de mayor frecuencia.",
        chart_routes(data.get("top_rutas", pd.DataFrame())),
        styles,
        chart_width,
    )
    _append_chart(
        story,
        "Vehículos con mayores costos",
        "Cada barra corresponde a un vehículo. El valor suma combustible y mantenimiento para ubicar unidades con mayor costo operativo.",
        chart_vehicle_costs(data.get("costos", pd.DataFrame())),
        styles,
        chart_width,
    )
    _append_chart(
        story,
        "Causas principales de retraso",
        "Cada sector del pastel muestra una causa de retraso y su proporción de casos. Sirve para distinguir problemas operativos dominantes.",
        chart_delay_causes(data.get("causas", pd.DataFrame())),
        styles,
        chart_width * 0.78,
    )
    _append_chart(
        story,
        "Rutas con mayor porcentaje de retraso",
        "Cada barra muestra la tasa de retraso por ruta. Valores altos indican rutas donde conviene revisar tráfico, distancia, clima o planeación.",
        chart_delayed_routes(data.get("rutas_retraso", pd.DataFrame())),
        styles,
        chart_width,
    )

    story.append(_p("Tablas resumen", styles["SectionTitle"]))
    _append_table(story, "Rutas más utilizadas", data.get("top_rutas", pd.DataFrame()), ["ruta_id", "ruta", "envios", "retraso_promedio_min"], styles, available_width)
    _append_table(story, "Operadores con más entregas", data.get("operadores_top", pd.DataFrame()), ["operador_id", "nombre_operador", "entregas", "retrasos", "retraso_promedio_min"], styles, available_width)
    _append_table(story, "Vehículos con mayor consumo", data.get("combustible_top", pd.DataFrame()), ["vehiculo_id", "litros", "costo", "rendimiento_promedio"], styles, available_width)
    _append_table(story, "Vehículos que requieren mantenimiento", data.get("mantenimiento_pendiente", pd.DataFrame()), ["mantenimiento_id", "vehiculo_id", "fecha", "tipo_mantenimiento", "requiere_atencion", "estado"], styles, available_width)

    story.append(PageBreak())
    story.append(_p("3. Modelos predictivos", styles["SectionTitle"]))
    linear = report.get("linear")
    if linear and not linear.extra.get("error"):
        formula = f"litros = {linear.extra.get('intercepto', 0):.2f} + {linear.extra.get('pendiente_distancia', 0):.4f} * distancia_km"
        story.append(_p("Regresión lineal: consumo de combustible", styles["SubTitle"]))
        story.append(_p(f"Objetivo: estimar litros de combustible usando distancia recorrida. Fórmula aproximada: {formula}.", styles["Body"]))
        story.append(_table(["Métrica", "Valor"], _metric_rows(linear.metrics), available_width * 0.56))
        _append_chart(story, "Distancia contra consumo", "Los puntos son entregas reales y la línea roja representa la predicción del modelo.", chart_linear_regression(linear.data), styles, chart_width)
    elif linear:
        story.append(_p(linear.extra.get("error", "No fue posible calcular regresión lineal."), styles["Body"]))

    multiple = report.get("multiple")
    if multiple and not multiple.extra.get("error"):
        story.append(_p("Regresión múltiple: predicción de retraso", styles["SubTitle"]))
        story.append(
            _p(
                "Objetivo: estimar minutos de retraso usando varias variables al mismo tiempo: distancia, carga, hora de salida, capacidad, kilometraje, consumo base, peaje y experiencia del operador.",
                styles["Body"],
            )
        )
        story.append(_table(["Métrica", "Valor"], _metric_rows(multiple.metrics), available_width * 0.56))
        _append_table(story, "Coeficientes principales", multiple.extra.get("coeficientes", pd.DataFrame()), ["variable", "coeficiente"], styles, available_width * 0.7)
    elif multiple:
        story.append(_p(multiple.extra.get("error", "No fue posible calcular regresión múltiple."), styles["Body"]))

    classifier = report.get("classifier")
    if classifier and not classifier.extra.get("error"):
        story.append(_p("Clasificación: entrega tarde", styles["SubTitle"]))
        story.append(_p("Objetivo: clasificar si una entrega llegará a tiempo o tarde. La matriz muestra aciertos en la diagonal y errores fuera de ella.", styles["Body"]))
        story.append(_table(["Métrica", "Valor"], _metric_rows(classifier.metrics), available_width * 0.56))
        _append_chart(story, "Matriz de confusión", "Filas: resultado real. Columnas: predicción. La diagonal contiene los aciertos del modelo.", chart_confusion_matrix(classifier.extra.get("matriz_confusion")), styles, chart_width * 0.72)
    elif classifier:
        story.append(_p(classifier.extra.get("error", "No fue posible calcular clasificación."), styles["Body"]))

    clusters = report.get("clusters")
    if clusters and not clusters.extra.get("error"):
        story.append(_p("KMeans y PCA: rutas similares", styles["SubTitle"]))
        story.append(
            _p(
                "KMeans agrupa rutas con comportamiento parecido. PCA reduce varias variables a dos componentes para dibujarlas: color igual significa cluster igual y punto más grande significa más envíos.",
                styles["Body"],
            )
        )
        story.append(_table(["Métrica", "Valor"], _metric_rows(clusters.metrics), available_width * 0.56))
        _append_chart(story, "Método del codo", "Compara inercia contra número de clusters. Una caída que empieza a estabilizarse ayuda a elegir k.", chart_elbow(clusters.extra.get("scores", pd.DataFrame())), styles, chart_width)
        _append_chart(story, "Índice de silueta", "Compara qué tan separados quedan los grupos. Valores más altos indican clusters más definidos.", chart_silhouette(clusters.extra.get("scores", pd.DataFrame())), styles, chart_width)
        _append_chart(story, "PCA de rutas agrupadas con KMeans", "Cada punto es una ruta. Los colores son clusters y el tamaño representa envíos registrados.", chart_pca_clusters(clusters.data), styles, chart_width)
        _append_table(
            story,
            "Resumen por cluster",
            data.get("cluster_summary", pd.DataFrame()),
            ["Cluster", "Rutas", "Envíos totales", "Distancia promedio km", "Retraso promedio min", "Tasa de retraso promedio %"],
            styles,
            available_width,
        )
    elif clusters:
        story.append(_p(clusters.extra.get("error", "No fue posible calcular KMeans y PCA."), styles["Body"]))

    story.append(_p("4. Lectura para toma de decisiones", styles["SectionTitle"]))
    story.append(
        _p(
            "Las rutas con más envíos indican demanda y frecuencia. Los vehículos con costo alto requieren revisión de combustible y mantenimiento. Las causas de retraso orientan acciones correctivas. Los modelos predictivos ayudan a anticipar consumo, retraso y puntualidad antes de ejecutar nuevas entregas.",
            styles["Body"],
        )
    )

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    buffer.seek(0)
    return buffer
