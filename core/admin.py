from django.contrib import admin
from .models import (
    Marca, Categoria, Proveedor,
    UserProfile, Producto,
    CodigoDescuento, Pedido, DetallePedido,
    ImportacionProductoExterno,
    Favorito, Comentario  # <-- Asegúrate de incluir los últimos modelos
)

# --- Registros simples (para que aparezcan en el admin) ---
admin.site.register(Marca)
admin.site.register(Categoria)
admin.site.register(Proveedor)
admin.site.register(UserProfile)
admin.site.register(CodigoDescuento)
admin.site.register(ImportacionProductoExterno)
admin.site.register(Favorito)
admin.site.register(Comentario)


# --- Registros con más detalle para el Admin ---

@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    """ Configuración del Admin para Productos """
    list_display = ('nombre', 'marca', 'categoria', 'precio', 'stock', 'genero', 'is_active', 'proveedor')
    list_filter = ('marca', 'categoria', 'genero', 'is_active', 'proveedor')
    search_fields = ('nombre', 'marca__nombre')
    list_editable = ('precio', 'stock', 'is_active') # Permite editar rápido desde la lista

class DetallePedidoInline(admin.TabularInline):
    """ Para ver los productos *dentro* de la vista del Pedido """
    model = DetallePedido
    extra = 0 # No mostrar campos vacíos extra
    readonly_fields = ('producto', 'cantidad', 'precio_unitario') # No se deben editar desde aquí

@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    """ Configuración del Admin para Pedidos """
    list_display = ('id', 'cliente', 'fecha_pedido', 'estado', 'total')
    list_filter = ('estado', 'fecha_pedido')
    search_fields = ('id', 'cliente__username')
    inlines = [DetallePedidoInline] # Muestra los detalles (productos) dentro del pedido
    readonly_fields = ('cliente', 'total') # El total y el cliente no deben cambiarse manualmente