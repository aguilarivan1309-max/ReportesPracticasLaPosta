from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("inventario", "0016_merge_usuario_etiquetaqr")]
    operations = [migrations.AddField(
        model_name="activo", name="plantilla_qr",
        field=models.CharField(
            choices=[("grande", "Grande, 8 × 5 cm (monitor, gabinete o impresora)"),
                     ("mediana", "Mediana, 6 × 4 cm (laptop o equipo mediano)"),
                     ("pequena", "Pequeña, 4 × 3 cm (accesorios)")],
            default="mediana", max_length=10, verbose_name="Tamaño de etiqueta",
            help_text="Selecciona el tamaño según el espacio disponible en el dispositivo.",
        ),
    )]
