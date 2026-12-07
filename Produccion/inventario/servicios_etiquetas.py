"""Etiquetas de La Posta en PDF, con medidas físicas para impresión al 100 %."""
from io import BytesIO
from pathlib import Path

from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth

from .servicios_qr import construir_url_qr, generar_imagen_qr

TAMANOS = {"grande": (80, 50), "mediana": (60, 40), "pequena": (40, 30)}
LOGO = Path(__file__).parent / "static/inventario/logo_posta.png"


def _lineas(texto, ancho, fuente, tamano):
    resultado, linea = [], ""
    for palabra in str(texto).split():
        candidata = f"{linea} {palabra}" if linea else palabra
        if stringWidth(candidata, fuente, tamano) <= ancho:
            linea = candidata
            continue
        if linea:
            resultado.append(linea)
            linea = ""
        for caracter in palabra:
            if linea and stringWidth(linea + caracter, fuente, tamano) > ancho:
                resultado.append(linea)
                linea = ""
            linea += caracter
    if linea:
        resultado.append(linea)
    return resultado


def generar_etiqueta_pdf(etiqueta):
    if not etiqueta.activa:
        raise ValueError("La etiqueta QR está desactivada.")
    activo = etiqueta.activo
    ancho_mm, alto_mm = TAMANOS[activo.plantilla_qr]
    ancho, alto = ancho_mm * mm, alto_mm * mm
    archivo = BytesIO()
    pdf = canvas.Canvas(archivo, pagesize=(ancho, alto))
    pdf.setTitle(f"Etiqueta {activo.numero_inventario}")
    pdf.setLineWidth(.5)
    pdf.roundRect(1*mm, 1*mm, ancho-2*mm, alto-2*mm, 2*mm)
    pequeno = activo.plantilla_qr == "pequena"
    cabecera = (7 if pequeno else 9)*mm
    logo_lado = (5 if pequeno else 7)*mm
    pdf.drawImage(str(LOGO), 3*mm, alto-cabecera, logo_lado, logo_lado,
                  preserveAspectRatio=True, anchor="c")
    pdf.setFont("Helvetica-Bold", 9 if pequeno else 12)
    pdf.drawString((9 if pequeno else 12)*mm, alto-(5.5 if pequeno else 6.5)*mm, "LA POSTA")
    pdf.line(3*mm, alto-cabecera-1*mm, ancho-3*mm, alto-cabecera-1*mm)

    # Most of the small label is reserved for the QR rather than shrinking its modules.
    qr_lado = (19 if pequeno else (26 if ancho_mm == 60 else 32))*mm
    qr_x, qr_y = 2*mm, (2 if pequeno else 3)*mm
    png = generar_imagen_qr(construir_url_qr(etiqueta))
    pdf.drawImage(ImageReader(png), qr_x, qr_y, qr_lado, qr_lado)
    tx = qr_x + qr_lado + .5*mm
    disponible = ancho - tx - 3*mm
    arriba = alto-cabecera-3*mm
    abajo = 3*mm
    tamano = 5.5 if pequeno else 8
    nombre = activo.articulo.nombre
    numero = activo.numero_inventario
    # Keep the full identifier and abbreviate long names with an explicit ellipsis.
    while tamano > 4.5:
        ids = _lineas(numero, disponible, "Helvetica-Bold", tamano)
        if (len(ids)+3)*tamano*1.18 + tamano*.6 <= arriba-abajo:
            break
        tamano -= .25
    nombres = _lineas(nombre, disponible, "Helvetica-Bold", tamano)
    if len(nombres) > 2:
        nombres = nombres[:2]
        while stringWidth(nombres[-1] + "...", "Helvetica-Bold", tamano) > disponible:
            nombres[-1] = nombres[-1][:-1]
        nombres[-1] += "..."
    pdf.setFont("Helvetica-Bold", tamano)
    y = arriba-tamano
    for grupo in (nombres, _lineas(numero, disponible, "Helvetica-Bold", tamano)):
        for linea in grupo:
            pdf.drawString(tx, y, linea)
            y -= tamano*1.18
        y -= tamano*.6
    # Description is optional and is clipped by lines, never by the PDF page.
    if not pequeno and activo.articulo.descripcion:
        tam_desc = 6
        pdf.setFont("Helvetica", tam_desc)
        lineas = _lineas(activo.articulo.descripcion, disponible, "Helvetica", tam_desc)
        cantidad = max(0, int((y-abajo)/(tam_desc*1.2)))
        for i, linea in enumerate(lineas[:cantidad]):
            if i == cantidad-1 and len(lineas) > cantidad:
                while stringWidth(linea + "...", "Helvetica", tam_desc) > disponible:
                    linea = linea[:-1]
                linea += "..."
            pdf.drawString(tx, y, linea)
            y -= tam_desc*1.2
    pdf.showPage()
    pdf.save()
    archivo.seek(0)
    return archivo
