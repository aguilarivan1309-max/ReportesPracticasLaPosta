from io import BytesIO
from pathlib import Path
from PIL import Image

import qrcode
from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from .models import Activo, EtiquetaQR


def construir_url_qr(etiqueta):
    token = etiqueta.token
    return f"{settings.QR_PUBLIC_BASE_URL.rstrip('/')}/{token}/"


def generar_imagen_qr(contenido):
    codigo = qrcode.QRCode(
        version=None, error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10, border=4,
    )
    codigo.add_data(contenido)
    codigo.make(fit=True)
    imagen = codigo.make_image(fill_color="black", back_color="white")
    imagen = imagen.convert("RGB")
    with Image.open(Path(__file__).parent / "static/inventario/logo_posta.png") as original:
        logo = original.convert("RGB")
        # Keep the overlay small; never cover finder patterns or the quiet zone.
        lado = int(imagen.width * .14)
        logo.thumbnail((lado, lado), Image.Resampling.LANCZOS)
        x, y = (imagen.width - logo.width) // 2, (imagen.height - logo.height) // 2
        margen = max(2, imagen.width // 150)
        from PIL import ImageDraw
        ImageDraw.Draw(imagen).rectangle(
            (x - margen, y - margen, x + logo.width + margen, y + logo.height + margen),
            fill="white",
        )
        imagen.paste(logo, (x, y))
    archivo = BytesIO()
    imagen.save(archivo, format="PNG")
    archivo.seek(0)
    return archivo


@transaction.atomic
def obtener_o_crear_etiqueta(activo_id):
    activo = get_object_or_404(Activo.objects.select_for_update(), pk=activo_id)
    return EtiquetaQR.objects.get_or_create(activo=activo)
