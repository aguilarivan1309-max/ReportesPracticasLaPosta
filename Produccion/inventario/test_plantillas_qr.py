from io import BytesIO
import re

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase, Client
from django.urls import reverse

from .models import Activo, Articulo, TipoBien, EstadoActivo, EtiquetaQR
from .servicios_etiquetas import generar_etiqueta_pdf, TAMANOS
from .servicios_qr import generar_imagen_qr, construir_url_qr


class PlantillasAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_superuser('admin_plantillas', password='ClavePruebas123')
        tipo = TipoBien.objects.create(nombre='Equipo')
        articulo = Articulo.objects.create(tipo_bien=tipo, nombre='Computadora portátil', descripcion='Equipo del área de inventario')
        estado = EstadoActivo.objects.create(nombre='Disponible')
        cls.activo = Activo.objects.create(numero_inventario='INV-2026-0002', articulo=articulo, estado=estado)

    def setUp(self):
        self.client.force_login(self.usuario)

    def url(self, nombre):
        return reverse('admin:inventario_activo_' + nombre, args=[self.activo.pk])

    def test_formulario_y_lista_muestran_opciones(self):
        respuesta = self.client.get(self.url('change'))
        self.assertContains(respuesta, 'Plantilla de etiqueta QR')
        self.assertContains(respuesta, 'Generar QR')
        self.assertContains(respuesta, 'Pequeña')
        self.assertContains(self.client.get(reverse('admin:inventario_activo_changelist')), 'Sin generar')

    def test_generacion_post_reutiliza_token(self):
        self.assertEqual(self.client.get(self.url('generar_qr')).status_code, 405)
        self.assertEqual(self.client.post(self.url('generar_qr')).status_code, 302)
        token = EtiquetaQR.objects.get(activo=self.activo).token
        self.client.post(self.url('generar_qr'))
        self.assertEqual(EtiquetaQR.objects.get(activo=self.activo).token, token)
        self.assertEqual(EtiquetaQR.objects.count(), 1)

    def test_generacion_requiere_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.usuario)
        self.assertEqual(cliente.post(self.url('generar_qr')).status_code, 403)

    def test_cambiar_plantilla_conserva_token(self):
        etiqueta = EtiquetaQR.objects.create(activo=self.activo)
        for plantilla in TAMANOS:
            response = self.client.post(self.url('change'), {
                'numero_inventario': self.activo.numero_inventario,
                'articulo': self.activo.articulo_id, 'estado': self.activo.estado_id,
                'plantilla_qr': plantilla, '_save': 'Guardar',
            })
            self.assertEqual(response.status_code, 302)
            self.activo.refresh_from_db()
            self.assertEqual(self.activo.plantilla_qr, plantilla)
            self.assertEqual(EtiquetaQR.objects.get(activo=self.activo).token, etiqueta.token)

    def test_plantilla_invalida_no_se_guarda(self):
        response = self.client.post(self.url('change'), {
            'numero_inventario': self.activo.numero_inventario,
            'articulo': self.activo.articulo_id, 'estado': self.activo.estado_id,
            'plantilla_qr': 'enorme',
        })
        self.assertEqual(response.status_code, 200)
        self.activo.refresh_from_db()
        self.assertEqual(self.activo.plantilla_qr, 'mediana')

    def test_png_pdf_y_enlaces(self):
        EtiquetaQR.objects.create(activo=self.activo)
        self.assertContains(self.client.get(self.url('change')), 'Descargar etiqueta PDF')
        self.assertContains(self.client.get(reverse('admin:inventario_activo_changelist')), 'Ver QR')
        for nombre, mime, inicio in [('qr', 'image/png', b'\x89PNG'), ('etiqueta', 'application/pdf', b'%PDF')]:
            response = self.client.get(self.url(nombre))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response['Content-Type'], mime)
            self.assertTrue(b''.join(response.streaming_content).startswith(inicio))
            self.assertIn('no-store', response['Cache-Control'])

    def test_inactivo_no_se_regenera_ni_descarga(self):
        etiqueta = EtiquetaQR.objects.create(activo=self.activo, activa=False)
        self.client.post(self.url('generar_qr'))
        etiqueta.refresh_from_db()
        self.assertFalse(etiqueta.activa)
        self.assertContains(self.client.get(self.url('change')), 'QR desactivado')
        for nombre in ['qr', 'etiqueta']:
            self.assertEqual(self.client.get(self.url(nombre)).status_code, 404)

    def test_descargar_no_crea_qr(self):
        for nombre in ['qr', 'etiqueta']:
            self.assertEqual(self.client.get(self.url(nombre)).status_code, 404)
        self.assertFalse(EtiquetaQR.objects.exists())

    def test_anonimo_no_accede(self):
        self.client.logout()
        for nombre in ['qr', 'etiqueta', 'generar_qr']:
            self.assertEqual(self.client.get(self.url(nombre)).status_code, 302)

    def test_permisos_personal_sin_permiso_y_solo_lectura(self):
        usuario = get_user_model().objects.create_user('lector', is_staff=True)
        self.client.force_login(usuario)
        EtiquetaQR.objects.create(activo=self.activo)
        self.assertEqual(self.client.get(self.url('etiqueta')).status_code, 403)
        usuario.user_permissions.add(Permission.objects.get(codename='view_activo'))
        self.assertEqual(self.client.get(self.url('etiqueta')).status_code, 200)
        self.assertEqual(self.client.post(self.url('generar_qr')).status_code, 403)

    def test_tamanos_pdf(self):
        etiqueta = EtiquetaQR.objects.create(activo=self.activo)
        for plantilla, (ancho, alto) in TAMANOS.items():
            etiqueta.activo.plantilla_qr = plantilla
            pdf = generar_etiqueta_pdf(etiqueta).getvalue()
            valores = re.search(rb'/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)', pdf)
            self.assertIsNotNone(valores)
            self.assertAlmostEqual(float(valores[1]), ancho*72/25.4, places=3)
            self.assertAlmostEqual(float(valores[2]), alto*72/25.4, places=3)

    def test_imagen_con_logo_y_datos_largos(self):
        from PIL import Image
        etiqueta = EtiquetaQR.objects.create(activo=self.activo)
        png = Image.open(generar_imagen_qr(construir_url_qr(etiqueta))).convert('RGB')
        self.assertTrue(any(r != g or g != b for r,g,b in png.getdata()))
        self.activo.numero_inventario = 'INV-' + '0'*46
        self.activo.articulo.nombre = 'Computadora portátil ' * 10
        for plantilla in TAMANOS:
            self.activo.plantilla_qr = plantilla
            etiqueta.activo = self.activo
            self.assertTrue(generar_etiqueta_pdf(etiqueta).getvalue().startswith(b'%PDF'))
