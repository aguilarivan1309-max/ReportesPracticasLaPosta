
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import redirect
from django.urls import path, reverse
from django.utils.html import format_html
from django.views.decorators.http import require_POST

from .servicios_qr import construir_url_qr, generar_imagen_qr, obtener_o_crear_etiqueta
from .servicios_etiquetas import generar_etiqueta_pdf
from .models import EtiquetaQR, EstadoComponente, Articulo, Factura, TipoBien, EstadoActivo, Ubicacion, Activo, Responsable, Proveedor, Componente, ComponenteInstalado, Movimiento


@admin.register(Factura)
class FacturaAdmin(admin.ModelAdmin):
    list_display = (
        "folio",
        "fecha_emision",
        "proveedor_nombre",
        "proveedor_rfc",
        "importe_total",
    )
    search_fields = (
        "folio",
        "proveedor_nombre",
        "proveedor_rfc",
    )
    list_filter = ("fecha_emision",)
    ordering = ("-fecha_emision",)


@admin.register(TipoBien)
class TipoBienAdmin(admin.ModelAdmin):
    list_display = (
        "nombre",
        "modo_control",
        "requiere_qr",
        "permite_instalacion",
        "activo",
    )
    search_fields = ("nombre", "descripcion")
    list_filter = (
        "modo_control",
        "requiere_qr",
        "activo",
    )


@admin.register(Articulo)
class ArticuloAdmin(admin.ModelAdmin):
    list_display = (
        "nombre",
        "tipo_bien",
        "marca",
        "modelo",
        "unidad_medida",
        "activo",
    )
    search_fields = (
        "nombre",
        "marca",
        "modelo",
    )
    list_filter = (
        "tipo_bien",
        "activo",
    )
@admin.register(EstadoActivo)
class EstadoActivoAdmin(admin.ModelAdmin):
    list_display = (
        "nombre",
        "descripcion",
        "activo",
    )
    search_fields = (
        "nombre",
        "descripcion",
    )
    list_filter = ("activo",)
    ordering = ("nombre",)
@admin.register(Ubicacion)
class UbicacionAdmin(admin.ModelAdmin):
    list_display = (
        "nombre",
        "ubicacion_padre",
        "activo",
    )
    search_fields = (
        "nombre",
        "descripcion",
    )
    list_filter = (
        "activo",
    )
    ordering = ("nombre",)


@admin.register(Responsable)
class ResponsableAdmin(admin.ModelAdmin):
    list_display = ("nombre", "apellidos", "numero_empleado", "correo", "activo")
    search_fields = ("nombre", "apellidos", "numero_empleado", "correo")
    list_filter = ("activo",)


@admin.register(Activo)
class ActivoAdmin(admin.ModelAdmin):
    change_form_template = "admin/inventario/activo/change_form.html"
    list_display = ("numero_inventario", "articulo", "estado", "ubicacion", "responsable", "enlace_qr")
    search_fields = ("numero_inventario", "numero_serie", "articulo__nombre")
    list_filter = ("estado", "ubicacion", "plantilla_qr")
    readonly_fields = ("vista_qr",)
    fieldsets = (
        (None, {"fields": ("numero_inventario", "articulo", "factura", "propuesta_origen",
                            "estado", "ubicacion", "responsable", "numero_serie",
                            "fecha_adquisicion", "observaciones")}),
        ("Plantilla de etiqueta QR", {"fields": ("plantilla_qr", "vista_qr"),
          "description": "Guarda los cambios antes de descargar. Imprime el PDF al 100 %, sin ajustar a página."}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("etiqueta_qr", "articulo")

    def get_urls(self):
        propias = [
            path("<int:pk>/qr/", self.admin_site.admin_view(self.imagen_qr), name="inventario_activo_qr"),
            path("<int:pk>/etiqueta.pdf", self.admin_site.admin_view(self.etiqueta_pdf), name="inventario_activo_etiqueta"),
            path("<int:pk>/generar-qr/", self.admin_site.admin_view(require_POST(self.generar_qr)), name="inventario_activo_generar_qr"),
        ]
        return propias + super().get_urls()

    def _activo(self, request, pk, cambiar=False):
        obj = self.get_object(request, str(pk))
        if obj is None:
            raise Http404
        permitido = self.has_change_permission(request, obj) if cambiar else self.has_view_permission(request, obj)
        if not permitido:
            raise PermissionDenied
        return obj

    @staticmethod
    def _etiqueta(obj):
        etiqueta = getattr(obj, "etiqueta_qr", None)
        if etiqueta is None or not etiqueta.activa:
            raise Http404("No hay una etiqueta QR activa para este equipo.")
        return etiqueta

    @admin.display(description="QR")
    def enlace_qr(self, obj):
        etiqueta = getattr(obj, "etiqueta_qr", None)
        if etiqueta is None:
            return "Sin generar"
        if not etiqueta.activa:
            return "Desactivado"
        return format_html('<a href="{}" target="_blank" rel="noopener">Ver QR</a>',
                           reverse("admin:inventario_activo_qr", args=[obj.pk]))

    @admin.display(description="Vista previa")
    def vista_qr(self, obj):
        if not obj or not obj.pk:
            return "Guarda el activo para poder generar su QR."
        etiqueta = getattr(obj, "etiqueta_qr", None)
        if etiqueta is None:
            return "Sin QR. Usa el botón Generar QR después de guardar el activo."
        if not etiqueta.activa:
            return "QR desactivado. No se puede visualizar ni descargar."
        imagen = reverse("admin:inventario_activo_qr", args=[obj.pk])
        return format_html(
            '<img src="{}" alt="QR del activo" width="180" height="180"><br>'
            '<a href="{}" target="_blank" rel="noopener">Ver QR</a> · '
            '<a href="{}">Descargar etiqueta PDF</a>',
            imagen, imagen, reverse("admin:inventario_activo_etiqueta", args=[obj.pk]),
        )

    def imagen_qr(self, request, pk):
        etiqueta = self._etiqueta(self._activo(request, pk))
        response = FileResponse(generar_imagen_qr(construir_url_qr(etiqueta)), content_type="image/png")
        response["Cache-Control"] = "no-store"
        return response

    def etiqueta_pdf(self, request, pk):
        obj = self._activo(request, pk)
        response = FileResponse(generar_etiqueta_pdf(self._etiqueta(obj)),
                                as_attachment=True, filename=f"etiqueta-{obj.numero_inventario}.pdf")
        response["Cache-Control"] = "no-store"
        return response

    def generar_qr(self, request, pk):
        self._activo(request, pk, cambiar=True)
        etiqueta, creada = obtener_o_crear_etiqueta(pk)
        if not etiqueta.activa:
            self.message_user(request, "El QR está desactivado; no se ha modificado.", messages.WARNING)
        else:
            self.message_user(request, "QR generado." if creada else "El activo ya tiene QR.")
        return redirect("admin:inventario_activo_change", pk)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        obj = self.get_object(request, object_id)
        contexto = dict(extra_context or {})
        contexto["puede_generar_qr"] = bool(
            obj and self.has_change_permission(request, obj) and not getattr(obj, "etiqueta_qr", None)
        )
        return super().change_view(request, object_id, form_url, contexto)

@admin.register(Proveedor)
class ProveedorAdmin(admin.ModelAdmin):
    list_display = ("nombre", "rfc", "contacto", "correo", "telefono", "activo")
    search_fields = ("nombre", "rfc", "contacto", "correo")
    list_filter = ("activo",)


@admin.register(Componente)
class ComponenteAdmin(admin.ModelAdmin):
    list_display = ("nombre", "numero_serie", "marca", "modelo", "estado", "activo")
    search_fields = ("nombre", "numero_serie", "marca", "modelo")
    list_filter = ("estado", "marca", "activo")


@admin.register(ComponenteInstalado)
class ComponenteInstaladoAdmin(admin.ModelAdmin):
    list_display = (
        "componente",
        "activo",
        "fecha_instalacion",
        "fecha_retiro",
    )
    search_fields = (
        "componente__nombre",
        "activo__numero_inventario",
    )
    search_fields = (
        "componente__nombre",
        "activo__numero_inventario",
    )
    list_filter = ("fecha_instalacion", "fecha_retiro")


@admin.register(Movimiento)
class MovimientoAdmin(admin.ModelAdmin):

    list_display = (
        "activo",
        "tipo",
        "fecha",
        "responsable_origen",
        "responsable_destino",
        "ubicacion_origen",
        "ubicacion_destino",
    )

    search_fields = (
        "activo__numero_inventario",
        "observaciones",
    )

    list_filter = ("tipo", "fecha")

    readonly_fields = ("fecha",)

@admin.register(EstadoComponente)
class EstadoComponenteAdmin(admin.ModelAdmin):
    list_display = ("nombre", "descripcion", "activo")
    search_fields = ("nombre", "descripcion")
    list_filter = ("activo",)
    ordering = ("nombre",)


@admin.register(EtiquetaQR)
class EtiquetaQRAdmin(admin.ModelAdmin):
    list_display = ("activo", "token", "activa", "fecha_generacion", "fecha_actualizacion")
    search_fields = ("activo__numero_inventario", "token")
    list_filter = ("activa", "fecha_generacion")
    readonly_fields = ("token", "fecha_generacion", "fecha_actualizacion")
