
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Ubicacion
from .pruebas_utils import crear_usuario
from .roles import ADMINISTRADOR, OPERADOR, CONSULTA


class UbicacionesAPITests(APITestCase):

    def setUp(self):
        self.padre = Ubicacion.objects.create(
            nombre="Edificio principal",
        )
        self.hija = Ubicacion.objects.create(
            nombre="Almacén",
            ubicacion_padre=self.padre,
        )

        self.url = "/api/ubicaciones/"
        self.detalle = f"/api/ubicaciones/{self.padre.pk}/"

    def entrar_como(self, rol):
        self.client.force_authenticate(user=crear_usuario(rol))

    def test_consulta_puede_listar_ubicaciones(self):
        self.entrar_como(CONSULTA)

        respuesta = self.client.get(self.url)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK,
        )

    def test_consulta_no_puede_crear_ubicaciones(self):
        self.entrar_como(CONSULTA)

        respuesta = self.client.post(
            self.url,
            {"nombre": "Nueva ubicación"},
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_operador_puede_crear_y_editar_ubicaciones(self):
        self.entrar_como(OPERADOR)

        respuesta = self.client.post(
            self.url,
            {
                "nombre": "Sala de servidores",
                "descripcion": "Área de infraestructura",
                "ubicacion_padre": self.padre.pk,
            },
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_201_CREATED,
            respuesta.data,
        )

        ubicacion_id = respuesta.data["id"]

        respuesta = self.client.patch(
            f"{self.url}{ubicacion_id}/",
            {"descripcion": "Descripción actualizada"},
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK,
            respuesta.data,
        )

    def test_operador_no_puede_desactivar_ubicaciones(self):
        self.entrar_como(OPERADOR)

        respuesta = self.client.delete(self.detalle)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.padre.refresh_from_db()
        self.assertTrue(self.padre.activo)

    def test_administrador_desactiva_sin_eliminar_ubicacion(self):
        self.entrar_como(ADMINISTRADOR)

        respuesta = self.client.delete(self.detalle)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertTrue(
            Ubicacion.objects.filter(pk=self.padre.pk).exists()
        )

        self.padre.refresh_from_db()
        self.assertFalse(self.padre.activo)

    def test_ubicacion_no_puede_ser_su_propio_padre(self):
        self.entrar_como(OPERADOR)

        respuesta = self.client.patch(
            f"{self.url}{self.padre.pk}/",
            {"ubicacion_padre": self.padre.pk},
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_400_BAD_REQUEST,
            respuesta.data,
        )

    def test_no_se_puede_generar_un_ciclo_en_la_jerarquia(self):
        self.entrar_como(OPERADOR)

        nieta = Ubicacion.objects.create(
            nombre="Oficina",
            ubicacion_padre=self.hija,
        )

        # La ubicación raíz no puede convertirse en hija de su nieta.
        respuesta = self.client.patch(
            f"{self.url}{self.padre.pk}/",
            {"ubicacion_padre": nieta.pk},
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_400_BAD_REQUEST,
            respuesta.data,
        )

    def test_no_se_puede_asignar_una_ubicacion_padre_inactiva(self):
        self.entrar_como(OPERADOR)

        self.padre.activo = False
        self.padre.save(update_fields=["activo"])

        respuesta = self.client.post(
            self.url,
            {
                "nombre": "Nueva oficina",
                "ubicacion_padre": self.padre.pk,
            },
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_400_BAD_REQUEST,
            respuesta.data,
        )

    def test_patch_puede_conservar_la_ubicacion_padre_actual(self):
        self.entrar_como(OPERADOR)

        respuesta = self.client.patch(
            f"{self.url}{self.hija.pk}/",
            {
                "nombre": "Almacén actualizado",
                "ubicacion_padre": self.padre.pk,
            },
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK,
            respuesta.data,
        )

        self.hija.refresh_from_db()
        self.assertEqual(
            self.hija.ubicacion_padre_id,
            self.padre.pk,
        )
