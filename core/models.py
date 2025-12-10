from django.db import models
from django.contrib.auth.models import User

# -----------------------------------------------------------------------------
# 1. MODELOS DE ORGANIZACIÓN (Para clasificar productos)
# -----------------------------------------------------------------------------

# En core/models.py

class Marca(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    logo = models.ImageField(upload_to='marcas_logos/', null=True, blank=True, help_text="Logo de la marca (opcional)") # <-- ¡AÑADIR ESTA LÍNEA!

    def __str__(self):
        return self.nombre

class Categoria(models.Model):
    """
    Categorías de zapatillas (ej: Running, Urbano, Basketball).
    """
    nombre = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name_plural = "Categorías"

    def __str__(self):
        return self.nombre

class Proveedor(models.Model):
    """
    Proveedores externos de los que se consume la API.
    """
    nombre = models.CharField(max_length=150)
    api_url = models.URLField(blank=True, null=True, help_text="URL de la API del proveedor")
    
    def __str__(self):
        return self.nombre

# -----------------------------------------------------------------------------
# 2. MODELO DE USUARIO (Perfil del Cliente)
# -----------------------------------------------------------------------------

class UserProfile(models.Model):
    """
    Extiende el modelo User de Django para añadir campos de cliente.
    El "Administrador" será un User con 'is_staff=True'.
    El "Cliente" será un User con 'is_staff=False'.
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    rut = models.CharField(max_length=12, blank=True, null=True, unique=True)
    direccion = models.CharField(max_length=255, blank=True, null=True)
    telefono = models.CharField(max_length=20, blank=True, null=True)
    # rut = models.CharField(max_length=12, blank=True, null=True) # Opcional si lo necesitas

    def __str__(self):
        return self.user.username

# -----------------------------------------------------------------------------
# 3. MODELO PRINCIPAL (Producto)
# -----------------------------------------------------------------------------
class GeneroChoices(models.TextChoices):
    HOMBRE = 'H', 'Hombre'
    MUJER = 'M', 'Mujer'
    UNISEX = 'U', 'Unisex'

class Producto(models.Model):
    """
    La zapatilla o producto en venta.
    """
    nombre = models.CharField(max_length=200)
    descripcion = models.TextField()
    precio = models.IntegerField(help_text="Precio en CLP")
    stock = models.PositiveIntegerField(default=0)
    genero = models.CharField(
        max_length=1, 
        choices=GeneroChoices.choices, 
        default=GeneroChoices.UNISEX
    )
    is_active = models.BooleanField(default=True, verbose_name="¿Está activo?")
    marca = models.ForeignKey(Marca, on_delete=models.PROTECT, related_name='productos')
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name='productos')
    
    # --- Requisito: Interno vs Externo ---
    # Si 'proveedor' es Nulo (vacío), es STOCK INTERNO.
    # Si 'proveedor' apunta a un Proveedor, es STOCK EXTERNO.
    proveedor = models.ForeignKey(Proveedor, on_delete=models.SET_NULL, null=True, blank=True, 
                                  help_text="Si está vacío es Stock Interno. Si no, es Externo.")
    
    imagen = models.ImageField(upload_to='productos/', null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.nombre} ({self.marca})"

# -----------------------------------------------------------------------------
# 4. MODELOS DE VENTAS (Para Pedidos y KPIs)
# -----------------------------------------------------------------------------

class CodigoDescuento(models.Model):
    """
    Códigos de descuento que se pueden aplicar a un Pedido.
    """
    codigo = models.CharField(max_length=50, unique=True)
    porcentaje_descuento = models.PositiveIntegerField(help_text="Ej: 10 para un 10%")
    es_activo = models.BooleanField(default=True)
    fecha_expiracion = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.codigo} ({self.porcentaje_descuento}%)"

class Pedido(models.Model):
    """
    La "boleta" o "compra" principal. Es el encabezado de la venta.
    """
    ESTADO_OPCIONES = [
        ('PENDIENTE', 'Pendiente'),
        ('PAGADO', 'Pagado'),
        ('ENVIADO', 'Enviado'),
        ('COMPLETADO', 'Completado'),
        ('CANCELADO', 'Cancelado'),
    ]
    
    cliente = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='pedidos')
    fecha_pedido = models.DateTimeField(auto_now_add=True)
    total = models.IntegerField()
    estado = models.CharField(max_length=20, choices=ESTADO_OPCIONES, default='PENDIENTE')
    descuento_aplicado = models.ForeignKey(CodigoDescuento, on_delete=models.SET_NULL, null=True, blank=True)

    METODO_PAGO_CHOICES = [
        ('TRADICIONAL', 'Pago Tradicional'),
        ('PAYPAL', 'PayPal'),
    ]
    
    def __str__(self):
        return f"Pedido #{self.id} - {self.cliente.username} - {self.estado}"

class DetallePedido(models.Model):
    """
    Los ítems específicos (zapatillas) dentro de un Pedido.
    """
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='detalles')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name='detalles_pedido')
    cantidad = models.PositiveIntegerField()
    precio_unitario = models.IntegerField(help_text="El precio del producto al momento de la compra")

    def __str__(self):
        return f"{self.cantidad} x {self.producto.nombre} (Pedido #{self.pedido.id})"

# -----------------------------------------------------------------------------
# 5. MODELO DE AUDITORÍA PARA IMPORTACIÓN DE PRODUCTOS EXTERNOS
# -----------------------------------------------------------------------------

class ImportacionProductoExterno(models.Model):
    """
    Registra el intento de importación de un producto desde una API externa,
    para auditoría y trazabilidad (como sugirió el equipo).
    """
    # Relaciones
    proveedor = models.ForeignKey(Proveedor, on_delete=models.CASCADE, related_name='importaciones')
    agregado_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='importaciones_realizadas')
    
    # Datos de la API
    id_externo = models.CharField(max_length=255, help_text="ID del producto en la API externa")
    nombre_producto = models.CharField(max_length=255, help_text="Nombre del producto importado")
    datos_raw = models.JSONField(help_text="Datos completos traídos de la API (JSON)")
    
    # Auditoría
    agregado_al_stock = models.BooleanField(default=False, help_text="Indica si se agregó al inventario (Tabla Producto)")
    creado_en = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Importación de {self.nombre_producto} (Proveedor: {self.proveedor.nombre})"
    
    # -----------------------------------------------------------------------------
# 6. MODELO DE LISTA DE DESEOS (FAVORITOS)
# -----------------------------------------------------------------------------

class Favorito(models.Model):
    """
    Modelo que conecta a un Usuario (cliente) con un Producto
    que ha marcado como favorito.
    """
    # El 'related_name' nos permite hacer user.favoritos.all()
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favoritos')
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='favoritos_de_usuarios')
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Esto es clave: previene que un usuario pueda
        # añadir el mismo producto a favoritos MÁS DE UNA VEZ.
        unique_together = ('user', 'producto')

    def __str__(self):
        return f'{self.user.username} - {self.producto.nombre}'
    

# -----------------------------------------------------------------------------
# 7. MODELO DE COMENTARIOS Y PUNTUACIÓN (REVIEWS)
# -----------------------------------------------------------------------------

class Comentario(models.Model):
    """
    Modelo para guardar la opinión y puntuación (1-5 estrellas)
    que un usuario deja sobre un producto.
    """
    RATING_CHOICES = (
        (1, '1 - Malo'),
        (2, '2 - Regular'),
        (3, '3 - Bueno'),
        (4, '4 - Muy Bueno'),
        (5, '5 - Excelente'),
    )

    # Conexión con el Producto y el Usuario
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='comentarios')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='comentarios')
    
    # Campos de la opinión
    texto = models.TextField(max_length=1000, verbose_name="Comentario")
    rating = models.IntegerField(choices=RATING_CHOICES, default=5, verbose_name="Puntuación")
    
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Un usuario solo puede dejar un comentario por producto
        unique_together = ('user', 'producto')
        ordering = ['-creado_en'] # Muestra los más nuevos primero

    def __str__(self):
        return f'Comentario de {self.user.username} sobre {self.producto.nombre}'