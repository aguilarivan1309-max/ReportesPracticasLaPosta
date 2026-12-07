# Plantillas QR en el administrador

Rama: feature/plantillas-qr-admin, basada en feature/tipos-bien-articulos.

## Uso

1. Abre el administrador de Django y entra en Inventario > Activos.
2. Crea o abre un activo y busca “Plantilla de etiqueta QR”.
3. Selecciona Grande (8 × 5 cm), Mediana (6 × 4 cm) o Pequeña (4 × 3 cm).
4. Guarda el activo. Si no tiene QR, usa “Generar QR”. Este botón usa los datos ya guardados.
5. Usa “Ver QR” o “Descargar etiqueta PDF”. La lista de activos también incluye el enlace al QR.
6. Imprime el PDF a tamaño real, al 100 %, sin ajustar a página.

La plantilla predeterminada es Mediana. Los activos existentes reciben ese tamaño sin cambiar su QR.
Cambiar el tamaño no modifica el token ni crea otra etiqueta. Un QR desactivado se muestra como tal y no permite descargar su imagen o PDF.
Las descargas requieren una sesión del administrador y permiso de consulta del activo. Generar QR requiere permiso de cambio y una solicitud POST protegida contra CSRF.

El logo mantiene sus colores; al imprimir con ribbon negro se imprimirá en un solo color. Los nombres demasiado largos se abrevian; el número de inventario se conserva completo. La descripción aparece cuando hay espacio.

## Comprobaciones del 6 de diciembre de 2026

- 111 pruebas automáticas correctas, incluidas 12 nuevas del administrador y las plantillas.
- Django check sin problemas; makemigrations --check --dry-run sin cambios pendientes.
- Migración 0017 aplicada en Docker local, con respaldo previo de PostgreSQL.
- Se revisaron los tres tamaños con nombres e identificadores normales y largos.
- Las seis muestras se renderizaron con PDFium a 203 y 300 dpi y se decodificaron con zxing-cpp: todas devolvieron el enlace esperado.
- Se verificaron los límites de página y se revisaron visualmente las muestras.
- Falta comprobar la impresión física y el escaneo con los dispositivos que se usarán en La Posta.

Las muestras de evidencias usan datos ficticios y un dominio .example; no corresponden a activos reales.
El enlace de un QR real conserva QR_PUBLIC_BASE_URL. Para escanear desde otro equipo, esa dirección debe ser accesible desde su red; localhost apunta al propio dispositivo.

## Ejecutar las pruebas

Desde la raíz del repositorio:

```bat
docker compose -f Produccion/compose.yaml up -d --build
docker compose -f Produccion/compose.yaml exec -T web python manage.py migrate
docker compose -f Produccion/compose.yaml exec -T web python manage.py test --noinput
```

Los resultados completos y tres muestras PDF/PNG están en evidencias/plantillas-qr.
