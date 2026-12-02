from rest_framework import status
from rest_framework.test import APITestCase

from .models import (
    TipoBien,
    Articulo,
    EstadoActivo,
    EstadoComponente,
)
from .pruebas_utils import crear_usuario
from .roles import ADMINISTRADOR, OPERADOR, CONSULTA


class CatalogosAPITests(APITestCase):

    def setUp(self):
        self.tipo = TipoBien.objects.create(
            nombre="Computadora",
            modo_control="individual",
        )

        self.articulo = Articulo.objects.create(
            tipo_bien=self.tipo,
            nombre="Laptop de prueba",
            unidad_medida="pieza",
        )

        self.estado_activo = EstadoActivo.objects.create(
            nombre="Disponible",
        )

        self.estado_componente = EstadoComponente.objects.create(
            nombre="En almacén",
        )

        self.catalogos = [
            {
                "url": "/api/tipos-bien/",
                "detalle": f"/api/tipos-bien/{self.tipo.pk}/",
                "nombre": "Nuevo tipo",
                "modelo": TipoBien,
                "objeto": self.tipo,
            },
            {
                "url": "/api/articulos/",
                "detalle": f"/api/articulos/{self.articulo.pk}/",
                "nombre": "Nuevo artículo",
                "modelo": Articulo,
                "objeto": self.articulo,
            },
            {
                "url": "/api/estados-activo/",
                "detalle": f"/api/estados-activo/{self.estado_activo.pk}/",
                "nombre": "Nuevo estado",
                "modelo": EstadoActivo,
                "objeto": self.estado_activo,
            },
            {
                "url": "/api/estados-componente/",
                "detalle": f"/api/estados-componente/{self.estado_componente.pk}/",
                "nombre": "Nuevo estado componente",
                "modelo": EstadoComponente,
                "objeto": self.estado_componente,
            },
        ]

    def entrar_como(self, rol):
        self.client.force_authenticate(user=crear_usuario(rol))

    def test_consulta_puede_listar_catalogos(self):
        self.entrar_como(CONSULTA)

        for catalogo in self.catalogos:
            with self.subTest(catalogo=catalogo["url"]):
                respuesta = self.client.get(catalogo["url"])
                self.assertEqual(respuesta.status_code, status.HTTP_200_OK)

    def test_consulta_no_puede_crear_catalogos(self):
        self.entrar_como(CONSULTA)

        for catalogo in self.catalogos:
            with self.subTest(catalogo=catalogo["url"]):
                respuesta = self.client.post(
                    catalogo["url"],
                    {"nombre": catalogo["nombre"]},
                    format="json",
                )
                self.assertEqual(
                    respuesta.status_code,
                    status.HTTP_403_FORBIDDEN,
                )

    def test_operador_puede_crear_y_editar_catalogos(self):
        self.entrar_como(OPERADOR)

        for catalogo in self.catalogos:
            with self.subTest(catalogo=catalogo["url"]):
                datos = {"nombre": catalogo["nombre"]}

                if catalogo["modelo"] == Articulo:
                    datos.update({
                        "tipo_bien": self.tipo.pk,
                        "unidad_medida": "pieza",
                    })

                respuesta = self.client.post(
                    catalogo["url"],
                    datos,
                    format="json",
                )
                self.assertEqual(
                    respuesta.status_code,
                    status.HTTP_201_CREATED,
                    respuesta.data,
                )

                respuesta = self.client.patch(
                    catalogo["detalle"],
                    {"descripcion": "Actualizado por operador"},
                    format="json",
                )
                self.assertEqual(
                    respuesta.status_code,
                    status.HTTP_200_OK,
                    respuesta.data,
                )

    def test_operador_no_puede_desactivar_catalogos(self):
        self.entrar_como(OPERADOR)

        for catalogo in self.catalogos:
            with self.subTest(catalogo=catalogo["url"]):
                respuesta = self.client.delete(catalogo["detalle"])
                self.assertEqual(
                    respuesta.status_code,
                    status.HTTP_403_FORBIDDEN,
                )
                catalogo["objeto"].refresh_from_db()
                self.assertTrue(catalogo["objeto"].activo)

    def test_administrador_desactiva_sin_eliminar(self):
        self.entrar_como(ADMINISTRADOR)

        for catalogo in self.catalogos:
            with self.subTest(catalogo=catalogo["url"]):
                respuesta = self.client.delete(catalogo["detalle"])
                self.assertEqual(
                    respuesta.status_code,
                    status.HTTP_204_NO_CONTENT,
                )

                self.assertTrue(
                    catalogo["modelo"].objects.filter(
                        pk=catalogo["objeto"].pk
                    ).exists()
                )

                catalogo["objeto"].refresh_from_db()
                self.assertFalse(catalogo["objeto"].activo)

    def test_articulo_no_acepta_tipo_bien_inactivo(self):
        self.entrar_como(OPERADOR)

        self.tipo.activo = False
        self.tipo.save(update_fields=["activo"])

        respuesta = self.client.post(
            "/api/articulos/",
            {
                "tipo_bien": self.tipo.pk,
                "nombre": "Artículo inválido",
                "unidad_medida": "pieza",
            },
            format="json",
        )

        self.assertEqual(
            respuesta.status_code,
            status.HTTP_400_BAD_REQUEST,
        )