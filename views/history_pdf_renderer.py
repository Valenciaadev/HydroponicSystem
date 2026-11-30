"""Isolated Agg + ReportLab renderer: no Qt, Core, credentials or destination."""
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib import rcParams
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import landscape, letter
from reportlab.platypus import Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from views.history_charts import draw_history_graphs


def render_pdf(payload):
    """Return complete PDF bytes; caller owns validation, commit and privacy."""
    for key in ("axes.labelcolor", "xtick.color", "ytick.color", "text.color"):
        rcParams[key] = "white"
    rcParams["axes.facecolor"] = "#1f2232"
    rcParams["axes.edgecolor"] = "white"
    # Match the existing landscape report slots, not the large live Qt canvas.
    figures = [Figure(figsize=size, facecolor="#1f2232")
               for size in ((4.8, 2.2), (4.8, 2.2), (9.6, 2.2))]
    axes = [figure.add_subplot(111) for figure in figures]
    owner = SimpleNamespace(ax1=axes[0], ax1_orp=axes[0].twinx(), ax2=axes[1], ax3=axes[2])
    def legend():
        left, left_labels = owner.ax1.get_legend_handles_labels()
        right, right_labels = owner.ax1_orp.get_legend_handles_labels()
        owner.ax1.legend(left + right, left_labels + right_labels)
    owner._set_dual_axis_legend = legend
    try:
        draw_history_graphs(owner, payload["filter"], payload["values"], payload["labels"])
        for axis in (owner.ax1, owner.ax1_orp, owner.ax2, owner.ax3):
            axis.margins(y=0.2)  # Space for annotations in compact report slots.
            if payload["labels"]:
                axis.tick_params(axis="x", labelrotation=30, labelsize=8)
            if len(payload["labels"]) > 6:
                axis.tick_params(axis="x", labelrotation=45, labelsize=8)
                # Keep every series/sample; thin only overlapping value captions.
                for caption in list(axis.texts):
                    position = caption.xy if hasattr(caption, "xy") else caption.get_position()
                    index = int(position[0])
                    last = len(payload["labels"]) - 1
                    if index != last and (index % 2 or index == last - 1):
                        caption.remove()
        images = []
        for figure in figures:
            FigureCanvasAgg(figure)
            image = io.BytesIO()
            figure.savefig(image, facecolor="#1f2232", bbox_inches="tight", dpi=150)
            image.seek(0)
            images.append(image)
        document = io.BytesIO()
        write_pdf_document(document, payload["rows"], payload["filter"], images,
                           str(Path(__file__).resolve().parents[1] / "assets/img/logo.png"), payload["year"])
        return document.getvalue()
    finally:
        for figure in figures:
            figure.clear()


def write_pdf_document(file_path, rows, filter_name, graph_images, logo_path, year):
    # Crear el PDF
    c = canvas.Canvas(file_path, pagesize=landscape(letter))
    width, height = landscape(letter)

    # --- PRIMERA PÁGINA (GRÁFICAS) ---
    # Fondo blanco para toda la página
    c.setFillColor(colors.white)
    c.rect(0, 0, width, height, fill=True, stroke=False)

    # Logo con transparencia
    c.drawImage(logo_path, 50, height - 140, width=100, height=100,
            preserveAspectRatio=True, mask='auto')

    # Texto HydroBox y filtro
    c.setFont("Helvetica-Bold", 36)
    c.setFillColor(colors.black)
    c.drawString(160, height - 100, "HydroBox")
    c.setFont("Helvetica", 12)
    c.drawString(160, height - 130, f"Periodo: {filter_name}")

    # Ajustar posición de las gráficas más abajo (inicio en height - 300)
    graph_height = (height - 350) / 2  # Altura para cada gráfica

    # Dos gráficas en la fila superior
    c.drawImage(ImageReader(graph_images[0]), 50, height - 300,
            width=(width-150)/2, height=graph_height,
            preserveAspectRatio=True, mask='auto')
    c.drawImage(ImageReader(graph_images[1]), (width-150)/2 + 100, height - 300,
            width=(width-150)/2, height=graph_height,
            preserveAspectRatio=True, mask='auto')

    # Una gráfica en la fila inferior (más ancha)
    c.drawImage(ImageReader(graph_images[2]), 50, height - 300 - graph_height - 30,
            width=width-100, height=graph_height,
            preserveAspectRatio=True, mask='auto')

    # Pie de página
    footer_text = (
        f"© {year} HydroBox. Proyecto académico realizado para fines educativos. "
        "Todos los derechos reservados."
    )
    c.setFont("Helvetica", 10)
    c.drawCentredString(width/2, 40, footer_text)
    c.setFont("Helvetica", 9)
    c.drawRightString(width - 36, 22, f"Página {c.getPageNumber()}")

    c.showPage()  # Terminar la primera página

    # --- SEGUNDA PÁGINA EN ADELANTE (DATOS EN TABLA) ---
    headers = ["pH", "ORP (mV)", "Agua (°C)", "Nivel (cm)", "Aire (°C)", "Humedad (%)", "Fecha y hora"]

    # Configurar estilo de tabla mejorado
    table_style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#7FD1B9")),  # Verde más brillante
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),  # Fondo blanco
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor("#1f2232")),  # Bordes oscuros
        ('FONTSIZE', (0, 1), (-1, -1), 10),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
    ])

    margin_top = 80
    margin_bottom = 50
    available_height = height - margin_top - margin_bottom
    row_height = 20
    max_rows_per_page = int(available_height // row_height) - 1

    current_row = 0
    total_rows = len(rows)

    while current_row < total_rows:
        # Fondo blanco para la página
        c.setFillColor(colors.white)
        c.rect(0, 0, width, height, fill=True, stroke=False)
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 18)
        c.drawString(56, height - 56, "Historial de mediciones")

        # Copy only the current page, not a header-prefixed list of all rows.
        page_data = [headers] + rows[current_row: current_row + max_rows_per_page]
        col_widths = [80, 80, 90, 80, 110, 80, 160]
        table = Table(page_data, colWidths=col_widths)
        table.setStyle(table_style)

        table_width, table_height = table.wrap(0, 0)
        x_position = (width - table_width) / 2
        y_position = height - margin_top - table_height

        table.drawOn(c, x_position, y_position)
        # Paint footer after the table, with explicit page-local font/color.
        c.setFont("Helvetica", 10)
        c.setFillColor(colors.black)
        c.drawCentredString(width/2, 40, footer_text)
        c.setFont("Helvetica", 9)
        c.drawRightString(width - 36, 22, f"Página {c.getPageNumber()}")

        current_row += max_rows_per_page

        if current_row < total_rows:
            c.showPage()

    c.save()

if __name__ == "__main__":
    try:
        result = render_pdf(json.loads(sys.stdin.buffer.read()))
        sys.stdout.buffer.write(result)
    except Exception as error:
        # Child diagnostics are private; never include rows/paths/exception text.
        sys.stderr.write(type(error).__name__ + "\n")
        raise SystemExit(1)
