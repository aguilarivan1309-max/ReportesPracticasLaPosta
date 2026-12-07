
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Responsable
from .pruebas_utils import crear_usuario
from .roles import ADMINISTRADOR, OPERADOR, CONSULTA


class ResponsablesAPITests(APITestCase):

    def setUp(self):
        self.responsable = Responsable.objects.create(
            nombre="Juan",
            apellidos="Pérez López",
            numero_empleado="EMP-001",
            correo="juan@example.com",
        )

        self.url = "/api/responsables/"
        self.detalle = f"{self.url}{self.responsable.pk}/"

    def entrar_como(self, rol):
        self.client.force_authenticate(user=crear_usuario(rol))

    def test_consulta_puede_listar_responsables(self):
        self.entrar_como(CONSULTA)

        respuesta = self.client.get(self.url)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK,
        )

    def test_consulta_no_puede_crear_responsables(self):
        self.entrar_como(CONSULTA)

        respuesta = self.client.post(
            self.url,
            {
                "nombre": "María",
                "apellidos": "López García",
            },
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_operador_puede_crear_y_editar_responsables(self):
        self.entrar_como(OPERADOR)

        respuesta = self.client.post(
            self.url,
            {
                "nombre": "María",
                "apellidos": "López García",
                "numero_empleado": "EMP-002",
                "correo": "maria@example.com",
            },
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_201_CREATED,
            respuesta.data,
        )

        responsable_id = respuesta.data["id"]

        respuesta = self.client.patch(
            f"{self.url}{responsable_id}/",
            {"correo": "maria.nuevo@example.com"},
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_200_OK,
            respuesta.data,
        )

    def test_operador_no_puede_desactivar_responsables(self):
        self.entrar_como(OPERADOR)

        respuesta = self.client.delete(self.detalle)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.responsable.refresh_from_db()
        self.assertTrue(self.responsable.activo)

    def test_administrador_desactiva_sin_eliminar_responsable(self):
        self.entrar_como(ADMINISTRADOR)

        respuesta = self.client.delete(self.detalle)

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertTrue(
            Responsable.objects.filter(
                pk=self.responsable.pk
            ).exists()
        )

        self.responsable.refresh_from_db()
        self.assertFalse(self.responsable.activo)

    def test_no_se_permite_numero_empleado_duplicado(self):
        self.entrar_como(OPERADOR)

        respuesta = self.client.post(
            self.url,
            {
                "nombre": "Pedro",
                "apellidos": "García Ruiz",
                "numero_empleado": "EMP-001",
                "correo": "pedro@example.com",
            },
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_400_BAD_REQUEST,
            respuesta.data,
        )

    def test_numero_empleado_puede_ser_nulo(self):
        self.entrar_como(OPERADOR)

        respuesta = self.client.post(
            self.url,
            {
                "nombre": "Ana",
                "apellidos": "Hernández",
                "numero_empleado": None,
                "correo": "ana@example.com",
            },
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_201_CREATED,
            respuesta.data,
        )
