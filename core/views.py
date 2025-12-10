# 1. Librerías Estándar de Python
import json
import requests
import os
import re
from functools import wraps
from datetime import datetime

from django.http import JsonResponse
from datetime import datetime
# 2. Componentes Core de Django
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import HttpResponse # Para Excel y PDF
from django.template.loader import get_template
from django.conf import settings
from django.db import transaction
from django.db.models import Sum, Count
from django.db.models.functions import TruncMonth

# 3. Componentes de Autenticación de Django
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.models import User, Group
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required, user_passes_test
from django.views.decorators.cache import never_cache

# 4. Librerías de Terceros (PDF/Excel)
from xhtml2pdf import pisa
from openpyxl import Workbook
from openpyxl.styles import Font
from django import forms
# 5. Imports Locales (Formularios y Modelos)
from .forms import CustomUserCreationForm, ProductForm, ComentarioForm, MarcaForm, CategoriaForm, CodigoDescuentoForm, ProveedorForm, UserProfileEditForm
from .models import Producto, UserProfile, Marca, Categoria, Proveedor, Pedido, DetallePedido, ImportacionProductoExterno, Favorito, Comentario, CodigoDescuento, Proveedor
import requests # For making API calls to PayPal
import json # For handling JSON data
from django.views.decorators.csrf import csrf_exempt # If your friend used this for webhooks/returns
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
import paypalrestsdk
import json
from django.urls import reverse
from django.db import transaction
import decimal


# -----------------------------------------------------------------------------
# VISTA DE LOGIN (TU PÁGINA DE INICIO)
# -----------------------------------------------------------------------------

def home(request):
    """
    Vista para la página de inicio (Login).
    Maneja tanto mostrar el formulario (GET) como recibir los datos (POST).
    """
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user() 
            
            logout(request) # Forzamos el cierre de cualquier sesión anterior
            login(request, user) # Inicia la nueva sesión
            
            if user.is_superuser:
                return redirect('administrador') # Al panel de admin
            
            elif user.groups.filter(name='Cliente').exists():
                messages.success(request, f'¡Bienvenido de vuelta, {user.username}!')
                return redirect('index') # Redirige al index del cliente
            
            else:
                messages.warning(request, "Tu cuenta no tiene un rol asignado.")
                return redirect('home') 
        else:
            messages.error(request, "Usuario o contraseña incorrectos.")
    
    else:
        form = AuthenticationForm()
    
    return render(request, 'registration/login.html', {'form': form})


# -----------------------------------------------------------------------------
# VISTA DE REGISTRO
# -----------------------------------------------------------------------------
def register(request):
    """
    Vista para registrar un nuevo Cliente (User).
    """
    if request.method == 'POST':
        formulario = CustomUserCreationForm(data=request.POST)         
        if formulario.is_valid():
            user = formulario.save()
            group, created = Group.objects.get_or_create(name='Cliente')
            user.groups.add(group)
            messages.success(request, "Usuario creado. ¡Ahora puedes iniciar sesión!")
            return redirect('home') 
        else:
            form = formulario 
    else:
        form = CustomUserCreationForm() 

    return render(request, 'registration/register.html', {'form': form})


# -----------------------------------------------------------------------------
# FUNCIONES DE VERIFICACIÓN DE ROL (PARA BLINDAR VISTAS)
# -----------------------------------------------------------------------------
def es_admin(user):
    """ Verifica si el usuario es Superusuario """
    return user.is_superuser

def es_cliente(user):
    """ Verifica si el usuario es del grupo Cliente y NO es admin """
    return user.groups.filter(name='Cliente').exists() and not user.is_superuser


# -----------------------------------------------------------------------------
# VISTA PARA GENERAR BOLETA PDF
# -----------------------------------------------------------------------------
# --- FUNCIÓN HELPER PARA ENCONTRAR ARCHIVOS ESTÁTICOS EN EL PDF ---
# --- FUNCIÓN HELPER PARA ENCONTRAR ARCHIVOS ESTÁTICOS EN EL PDF ---
def link_callback(uri, rel):
    """
    Convierte rutas HTML (ej: /static/img/logo.png) a rutas
    absolutas del disco duro (ej: C:/.../staticfiles/img/logo.png)
    para que xhtml2pdf pueda encontrar las imágenes.
    """
    # Usa STATIC_ROOT (la carpeta 'staticfiles' que acabas de crear)
    static_root = settings.STATIC_ROOT

    # Normaliza la URL (quita /static/ inicial)
    sUrl = settings.STATIC_URL       # /static/
    mUrl = settings.MEDIA_URL        # /media/
    mRoot = settings.MEDIA_ROOT      # .../media/

    if uri.startswith(sUrl):
        path = os.path.join(static_root, uri.path[len(sUrl):])
    elif uri.startswith(mUrl):
        path = os.path.join(mRoot, uri.path[len(mUrl):])
    else:
        return uri # No es un archivo estático o media

    # Asegurarse de que el archivo exista
    if not os.path.isfile(path):
        print(f"ADVERTENCIA (xhtml2pdf): Archivo no encontrado - {path}")
        return uri

    return path

def link_callback(uri, rel):
    """
    Convierte rutas HTML (ej: /static/img/logo.png) a rutas
    absolutas del disco duro (ej: C:/.../staticfiles/img/logo.png)
    para que xhtml2pdf pueda encontrar las imágenes y CSS.
    """
    # Usa STATIC_ROOT si está definido, si no, usa STATICFILES_DIRS
    if settings.DEBUG:
        static_root = settings.STATICFILES_DIRS[0] if settings.STATICFILES_DIRS else settings.STATIC_ROOT
    else:
        static_root = settings.STATIC_ROOT

    # Normaliza la URL (quita /static/ inicial)
    sUrl = settings.STATIC_URL       # /static/
    mUrl = settings.MEDIA_URL        # /media/
    mRoot = settings.MEDIA_ROOT      # .../media/

    if uri.startswith(sUrl):
        path = os.path.join(static_root, uri.path[len(sUrl):])
    elif uri.startswith(mUrl):
        path = os.path.join(mRoot, uri.path[len(mUrl):])
    else:
        return uri # No es un archivo estático o media

    # Asegurarse de que el archivo exista
    if not os.path.isfile(path):
        print(f"ADVERTENCIA (xhtml2pdf): Archivo no encontrado - {path}")
        return uri

    return path

@login_required(login_url='home')
# Esta vista puede ser usada por Clientes O Admins, así que solo pedimos login
def generar_boleta_pdf(request, pk):
    """
    Genera la boleta en PDF para un pedido específico, incluyendo el desglose de descuentos.
    """
    try:
        # 1. Busca el pedido, asegurando traer los detalles
        pedido = get_object_or_404(Pedido.objects.prefetch_related('detalles__producto'), pk=pk)

        # 2. (Seguridad) Solo el cliente dueño o un admin pueden ver la boleta
        if not request.user.is_superuser and pedido.cliente != request.user:
            messages.error(request, "No tienes permiso para ver esta boleta.")
            return redirect('index')

        # --- INICIO: CÁLCULO DE DESGLOSE PARA LA BOLETA (NUEVO) ---
        detalles = pedido.detalles.all()
        
        # Calcular el total base (sin descuento)
        total_base = sum(detalle.cantidad * detalle.precio_unitario for detalle in detalles)

        monto_descuento = 0
        codigo_descuento_obj = None

        # Calcular el descuento si aplica
        if pedido.descuento_aplicado:
            codigo_descuento_obj = pedido.descuento_aplicado
            porcentaje = codigo_descuento_obj.porcentaje_descuento / 100
            monto_descuento = int(total_base * porcentaje)
        # --- FIN: CÁLCULO DE DESGLOSE ---

        # 3. Carga la plantilla HTML de la boleta
        template = get_template('core/boleta_template.html')

        # 4. Rellena la plantilla con los datos (contexto)
        context = {
            'pedido': pedido,
            'STATIC_ROOT': settings.STATIC_ROOT,
            'total_base': total_base, # PASAMOS EL TOTAL BASE
            'monto_descuento': monto_descuento, # PASAMOS EL MONTO DESCONTADO EN DINERO
            'codigo_descuento_obj': codigo_descuento_obj, # PASAMOS EL OBJETO DE DESCUENTO
            'detalles': detalles, # Aseguramos que los detalles estén en el contexto
        }
        html = template.render(context)

        # 5. Crea el objeto PDF
        response = HttpResponse(content_type='application/pdf')
        # 'inline' abre el PDF en el navegador. 'attachment' lo descargaría.
        response['Content-Disposition'] = f'inline; filename="boleta_pedido_{pk}.pdf"'

        # 6. Convierte el HTML a PDF usando xhtml2pdf
        pisa_status = pisa.CreatePDF(
            html,               # El HTML renderizado
            dest=response,      # El objeto HttpResponse
            link_callback=link_callback # ¡Nuestra función helper para imágenes!
        )

        if pisa_status.err:
            return HttpResponse('Error al generar el PDF: %s' % pisa_status.err)

        return response

    except Exception as e:
        messages.error(request, f"Error al generar la boleta: {e}")
        return redirect('order_history')
    


# -----------------------------------------------------------------------------
# DECORADORES PERSONALIZADOS (PARA REDIRECCIÓN LIMPIA)
# -----------------------------------------------------------------------------

def admin_required(view_func):
    """
    Decorador personalizado que verifica si es Admin.
    Si no lo es, redirige a 'index' (la tienda) SIN añadir '?next'.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not es_admin(request.user):
            messages.warning(request, 'No tienes permiso para acceder a esta página.')
            return redirect('index') # Redirección simple
        return view_func(request, *args, **kwargs)
    return _wrapped_view

def cliente_required(view_func):
    """
    Decorador personalizado que verifica si es Cliente.
    Si no lo es (ej: es Admin), redirige a 'administrador' SIN añadir '?next'.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not es_cliente(request.user):
            messages.warning(request, 'No tienes permiso para acceder a esta página.')
            return redirect('administrador') # Redirección simple
        return view_func(request, *args, **kwargs)
    return _wrapped_view

# -----------------------------------------------------------------------------
# VISTA PRINCIPAL DEL CLIENTE
# -----------------------------------------------------------------------------
# ... (asegúrate que DetallePedido, Sum, Count, Producto estén importados) ...
@never_cache
@login_required(login_url='home')
@cliente_required 
def index(request):
    """
    Vista para la página principal del cliente.
    Muestra las marcas con logo y los productos más vendidos o recientes.
    """
    
    # --- Marcas con logo ---
    marcas_con_logo = Marca.objects.filter(
        logo__isnull=False
    ).exclude(logo='').order_by('nombre')
    
    # --- Productos más vendidos ---
    top_vendidos_raw = (
        DetallePedido.objects.filter(pedido__estado='COMPLETADO')
        .values('producto')
        .annotate(total_vendido=Sum('cantidad'))
        .order_by('-total_vendido')[:4]
    )
    
    productos_ids = [item['producto'] for item in top_vendidos_raw]
    
    productos_destacados = Producto.objects.filter(
        id__in=productos_ids,
        is_active=True
    )
    
    # Si no hay ventas aún, mostrar los 4 productos más recientes
    if not productos_destacados.exists():
        productos_destacados = Producto.objects.filter(
            is_active=True
        ).order_by('-creado_en')[:4]
    
    context = {
        'marcas_con_logo': marcas_con_logo,
        'productos_destacados': productos_destacados,
    }
    
    return render(request, 'core/index.html', context)

@login_required(login_url='home') 
@cliente_required # <--- Decorador crucial para clientes
def perfil(request):
    """
    Vista para el perfil del usuario, usando UserProfileEditForm para 
    manejar la actualización segura de User y UserProfile.
    """
    
    # 1. Obtenemos el perfil (o lo creamos si no existe)
    profile, created = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        # 2. Manejo del POST: Pasamos la instancia y el objeto user para inicializar
        form = UserProfileEditForm(request.POST, instance=profile, user=request.user)
        
        if form.is_valid():
            try:
                # 3. Guardado seguro (actualiza User y Profile)
                form.save()
                messages.success(request, '¡Tu perfil ha sido actualizado con éxito!')
                return redirect('perfil') 
            except Exception as e:
                messages.error(request, f'Error al guardar el perfil. Revisa los datos. ({e})')
        else:
            # Los errores del formulario se mostrarán en la plantilla
            messages.error(request, 'Hay errores de validación. Por favor, revisa el formulario.')
    else:
        # 4. Manejo del GET: Carga el formulario con datos iniciales
        form = UserProfileEditForm(instance=profile, user=request.user)

    context = {
        'form': form,
        'profile': profile,
    }
    
    # 5. Renderizamos la plantilla (asumimos que la plantilla se llama 'perfil.html')
    return render(request, 'core/perfil.html', context)
# -----------------------------------------------------------------------------
# VISTAS DEL DASHBOARD DE ADMINISTRADOR
# -----------------------------------------------------------------------------
@never_cache 
@login_required(login_url='home')
@admin_required 
def admin_dashboard(request):
    """
    Vista para el panel de administrador personalizado.
    ¡Lógica de Ventas y Top Productos AHORA CUENTAN SOLO 'COMPLETADO'!
    """
    
    # --- 1. Lógica para los KPIs (Tarjetas) ---
    total_clientes = User.objects.filter(is_staff=False).count()
    ventas = Pedido.objects.filter(estado='COMPLETADO').aggregate(total_ventas=Sum('total'))['total_ventas'] or 0
    productos_agotados = Producto.objects.filter(is_active=True, stock=0).count() 
    pedidos_pendientes = Pedido.objects.filter(estado='PAGADO').count() 
    
    # --- 2. Lógica para el Gráfico de Ventas por Mes ---
    sales_data_list = [0] * 12 
    current_year = datetime.now().year
    pedidos_del_anio = Pedido.objects.filter(fecha_pedido__year=current_year, estado='COMPLETADO') 
    
    ventas_por_mes = pedidos_del_anio.annotate(
        month=TruncMonth('fecha_pedido')
    ).values('month').annotate(monthly_total=Sum('total')).order_by('month')
    
    for venta in ventas_por_mes:
        mes_index = venta['month'].month - 1 
        sales_data_list[mes_index] = venta['monthly_total']

    # --- 3. Lógica para el Gráfico de Top 5 Productos (¡CORREGIDO!) ---
    
    # --- ¡CAMBIO IMPORTANTE! ---
    # Filtramos solo los Detalles de Pedidos que pertenezcan a un Pedido "COMPLETADO"
    top_productos = DetallePedido.objects.filter(pedido__estado='COMPLETADO') \
                                         .values('producto__nombre') \
                                         .annotate(total_vendido=Sum('cantidad')) \
                                         .order_by('-total_vendido')[:5] 
    
    top_productos_labels = [] 
    top_productos_data = []   
    
    for item in top_productos:
        top_productos_labels.append(item['producto__nombre'])
        top_productos_data.append(item['total_vendido'])
    
    # --- 4. Preparamos el contexto para la plantilla ---
    context = {
        'total_clientes': total_clientes,
        'total_ventas': ventas,
        'productos_agotados': productos_agotados,
        'pedidos_pendientes': pedidos_pendientes,
        'sales_data_json': json.dumps(sales_data_list),
        'top_productos_labels_json': json.dumps(top_productos_labels),
        'top_productos_data_json': json.dumps(top_productos_data),
    }
    
    return render(request, 'core/administrador/index.html', context)

# -----------------------------------------------------------------------------
# CRUD DE PRODUCTOS (administrador)
# -----------------------------------------------------------------------------

@login_required(login_url='home') 
@admin_required # <-- ¡DECORADOR PERSONALIZADO!
def product_list(request):
    """
    Vista para listar todos los productos en el dashboard. (READ)
    """
    productos = Producto.objects.all()
    context = {'productos': productos}
    return render(request, 'core/administrador/product_list.html', context)

@login_required(login_url='home')
@admin_required # <-- ¡DECORADOR PERSONALIZADO!
def product_create(request):
    """
    Vista para añadir un nuevo producto. (CREATE)
    """
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES or None)
        if form.is_valid():
            form.save() 
            messages.success(request, '¡Producto añadido exitosamente!')
            return redirect('product_list') 
        else:
            messages.error(request, 'Error al añadir el producto. Revisa el formulario.')
    else:
        form = ProductForm()
    
    context = {'form': form}
    return render(request, 'core/administrador/product_form.html', context)

@login_required(login_url='home')
@admin_required # <-- ¡DECORADOR PERSONALIZADO!
def product_update(request, pk):
    """
    Vista para actualizar un producto existente. (UPDATE)
    """
    producto = get_object_or_404(Producto, pk=pk)
    
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES or None, instance=producto)
        if form.is_valid():
            form.save()
            messages.success(request, '¡Producto actualizado exitosamente!')
            return redirect('product_list')
        else:
            messages.error(request, 'Error al actualizar. Revisa el formulario.')
    else:
        form = ProductForm(instance=producto)
    
    context = {'form': form, 'producto': producto}
    return render(request, 'core/administrador/product_form.html', context)

@login_required(login_url='home')
@admin_required # <-- ¡DECORADOR PERSONALIZADO!
def product_delete(request, pk):
    """
    Vista para eliminar un producto (DELETE).
    """
    producto = get_object_or_404(Producto, pk=pk)
    
    if request.method == 'POST':
        try:
            # Primero verificamos si está protegido
            if producto.detalles_pedido.exists():
                 messages.error(request, f'Error: El producto "{producto.nombre}" no se puede eliminar porque está asociado a pedidos existentes.')
            else:
                producto.delete()
                messages.success(request, f'¡Producto "{producto.nombre}" eliminado exitosamente!')
        except Exception as e:
            messages.error(request, f'Error al eliminar: {e}.')
        
        return redirect('product_list')
    
    context = {'producto': producto}
    return render(request, 'core/administrador/product_confirm_delete.html', context)

# -----------------------------------------------------------------------------
# GESTIÓN DE MARCAS (ADMIN)
# -----------------------------------------------------------------------------

@login_required(login_url='home') 
@admin_required 
def marca_list(request):
    """ Muestra todas las marcas. (READ) """
    marcas = Marca.objects.all().order_by('nombre')
    context = {'marcas': marcas}
    return render(request, 'core/administrador/marca_list.html', context)
@login_required(login_url='home')
@admin_required
def marca_create(request):
    """ Añade una nueva marca. (CREATE) """
    if request.method == 'POST':
        # Usamos request.FILES para la imagen del logo
        form = MarcaForm(request.POST, request.FILES) 
        if form.is_valid():
            form.save()
            messages.success(request, '¡Marca creada exitosamente!')
            return redirect('marca_list')
        else:
            messages.error(request, 'Error al crear la marca. Revisa el formulario.')
    else:
        form = MarcaForm()
        
    context = {'form': form}
    return render(request, 'core/administrador/marca_form.html', context)

@login_required(login_url='home')
@admin_required
def marca_update(request, pk):
    """ Edita una marca existente. (UPDATE) """
    marca = get_object_or_404(Marca, pk=pk)
    if request.method == 'POST':
        # Pasamos la instancia para que el formulario sepa cuál editar
        form = MarcaForm(request.POST, request.FILES, instance=marca) 
        if form.is_valid():
            form.save()
            messages.success(request, f'Marca "{marca.nombre}" actualizada exitosamente!')
            return redirect('marca_list')
        else:
            messages.error(request, 'Error al actualizar. Revisa el formulario.')
    else:
        form = MarcaForm(instance=marca)
        
    context = {'form': form, 'marca': marca}
    return render(request, 'core/administrador/marca_form.html', context)

@login_required(login_url='home')
@admin_required
def marca_delete(request, pk):
    """ Elimina una marca. (DELETE) """
    marca = get_object_or_404(Marca, pk=pk)
    
    if request.method == 'POST':
        try:
            # Revisa si la marca tiene productos asociados (protección de BD)
            if Producto.objects.filter(marca=marca).exists():
                messages.error(request, f'No se puede eliminar la marca "{marca.nombre}" porque tiene productos asociados.')
            else:
                # Si el logo existe, lo borramos del disco
                if marca.logo:
                    os.remove(marca.logo.path) 
                marca.delete()
                messages.success(request, 'Marca eliminada exitosamente.')
        except Exception as e:
            messages.error(request, f'Hubo un error al eliminar: {e}.')
            
        return redirect('marca_list')
    
    # Muestra la confirmación (GET)
    context = {'marca': marca}
    return render(request, 'core/administrador/marca_confirm_delete.html', context)
# Asegúrate de que Categoria y CategoriaForm estén importados al inicio

# -----------------------------------------------------------------------------
# GESTIÓN DE CATEGORÍAS (ADMIN)
# -----------------------------------------------------------------------------

@login_required(login_url='home') 
@admin_required 
def categoria_list(request):
    """ Muestra todas las categorías. (READ) """
    categorias = Categoria.objects.all().order_by('nombre')
    context = {'categorias': categorias}
    return render(request, 'core/administrador/categoria_list.html', context)

@login_required(login_url='home')
@admin_required
def categoria_create(request):
    """ Añade una nueva categoría. (CREATE) """
    if request.method == 'POST':
        form = CategoriaForm(request.POST) 
        if form.is_valid():
            form.save()
            messages.success(request, '¡Categoría creada exitosamente!')
            return redirect('categoria_list')
        else:
            messages.error(request, 'Error al crear la categoría. Revisa el formulario.')
    else:
        form = CategoriaForm()
        
    context = {'form': form}
    return render(request, 'core/administrador/categoria_form.html', context)

@login_required(login_url='home')
@admin_required
def categoria_update(request, pk):
    """ Edita una categoría existente. (UPDATE) """
    categoria = get_object_or_404(Categoria, pk=pk)
    if request.method == 'POST':
        form = CategoriaForm(request.POST, instance=categoria) 
        if form.is_valid():
            form.save()
            messages.success(request, f'Categoría "{categoria.nombre}" actualizada exitosamente!')
            return redirect('categoria_list')
        else:
            messages.error(request, 'Error al actualizar. Revisa el formulario.')
    else:
        form = CategoriaForm(instance=categoria)
        
    context = {'form': form, 'categoria': categoria}
    return render(request, 'core/administrador/categoria_form.html', context)

@login_required(login_url='home')
@admin_required
def categoria_delete(request, pk):
    """ Elimina una categoría. (DELETE) """
    categoria = get_object_or_404(Categoria, pk=pk)
    
    if request.method == 'POST':
        try:
            # Revisa si la categoría tiene productos asociados (protección de BD)
            if Producto.objects.filter(categoria=categoria).exists():
                messages.error(request, f'No se puede eliminar la categoría "{categoria.nombre}" porque tiene productos asociados.')
            else:
                categoria.delete()
                messages.success(request, 'Categoría eliminada exitosamente.')
        except Exception as e:
            messages.error(request, f'Hubo un error al eliminar: {e}.')
            
        return redirect('categoria_list')
    
    # Muestra la confirmación (GET)
    context = {'categoria': categoria}
    return render(request, 'core/administrador/categoria_confirm_delete.html', context)
# -----------------------------------------------------------------------------
# GESTIÓN DE PEDIDOS (ADMIN)
# -----------------------------------------------------------------------------

@login_required(login_url='home') 
@admin_required # Protegido para admins
def order_list(request):
    """
    Vista para listar todos los pedidos de los clientes. (READ)
    """
    # Obtenemos todos los pedidos. Usamos 'select_related' para traer
    # los datos del cliente en la misma consulta (más eficiente).
    pedidos = Pedido.objects.all().select_related('cliente').order_by('-fecha_pedido') # Más nuevos primero
    
    context = {
        'pedidos': pedidos
    }
    return render(request, 'core/administrador/order_list.html', context)

@login_required(login_url='home') 
@admin_required 
def order_detail(request, pk):
    """
    Vista para mostrar el detalle de un pedido específico,
    incluyendo el cálculo del descuento aplicado.
    """
    
    pedido = get_object_or_404(
        Pedido.objects.prefetch_related('detalles__producto__marca', 'detalles'), 
        pk=pk
    )
    
    estado_antiguo = pedido.estado
    
    # --- VALIDACIÓN DE ESTADO CERRADO ---
    estados_cerrados = ['COMPLETADO', 'CANCELADO']
    esta_cerrado = pedido.estado in estados_cerrados
    # -------------------------------------

    if request.method == 'POST':
        # ¡IMPORTANTE! Si el pedido está cerrado, ignora cualquier POST
        if esta_cerrado:
            messages.error(request, '¡Este pedido está cerrado y no se puede modificar!')
            return redirect('order_detail', pk=pk)

        # Lógica de POST (Actualizar estado, devolver/re-descontar stock)
        # ... (Toda la lógica de POST que enviaste es correcta y se mantiene) ...
        
        nuevo_estado = request.POST.get('nuevo_estado')
        valid_states = [estado[0] for estado in Pedido.ESTADO_OPCIONES]
        
        if nuevo_estado in valid_states:
            
            # --- Lógica de Devolución de Stock (CANCELADO) ---
            if nuevo_estado == 'CANCELADO' and estado_antiguo == 'PAGADO':
                try:
                    with transaction.atomic():
                        for detalle in pedido.detalles.all():
                            producto = detalle.producto
                            producto.stock += detalle.cantidad 
                            producto.save()
                        
                        pedido.estado = nuevo_estado
                        pedido.save()
                        messages.success(request, f'¡Pedido N°{pedido.id} cancelado! El stock ha sido devuelto.')
                except Exception as e:
                    messages.error(request, f'Hubo un error al devolver el stock: {e}')

            # --- Lógica para re-descontar stock (PAGADO) ---
            elif nuevo_estado == 'PAGADO' and estado_antiguo == 'CANCELADO':
                stock_suficiente = True
                for detalle in pedido.detalles.all():
                    if detalle.producto.stock < detalle.cantidad:
                        stock_suficiente = False
                        messages.error(request, f'No se puede reactivar. Stock insuficiente para "{detalle.producto.nombre}".')
                        break 
                
                if stock_suficiente:
                    with transaction.atomic():
                        for detalle in pedido.detalles.all():
                            detalle.producto.stock -= detalle.cantidad
                            detalle.producto.save()
                        
                        pedido.estado = nuevo_estado
                        pedido.save()
                        messages.success(request, f'¡Pedido N°{pedido.id} reactivado! El stock ha sido descontado.')

            # --- Cambio de estado normal ---
            else:
                pedido.estado = nuevo_estado
                pedido.save()
                messages.success(request, f'¡Estado del Pedido N°{pedido.id} actualizado a "{pedido.get_estado_display()}"!')

        else:
            messages.error(request, '¡Estado no válido!')
        
        return redirect('order_detail', pk=pk)

    # --- INICIO: LÓGICA DE CÁLCULO DE DESCUENTO Y CONTEXTO (GET) ---
    
    # 1. Calcular el total base (sumando todos los detalles)
    total_base = sum(detalle.cantidad * detalle.precio_unitario for detalle in pedido.detalles.all())

    monto_descuento = 0
    codigo_descuento_obj = None
    
    # 2. Calcular el monto de descuento si se aplicó un código
    if pedido.descuento_aplicado:
        codigo_descuento_obj = pedido.descuento_aplicado
        porcentaje = codigo_descuento_obj.porcentaje_descuento / 100
        
        # El monto de descuento se calcula sobre el total base
        monto_descuento = int(total_base * porcentaje)

        # Sanity check: Total guardado en BD debe ser igual a Total Base - Monto Descuento
        # if pedido.total != (total_base - monto_descuento):
        #     messages.warning(request, "Advertencia: El total final del pedido no coincide con el cálculo actual de descuento.")
    
    # Preparamos el contexto
    context = {
        'pedido': pedido,
        'estado_opciones': Pedido.ESTADO_OPCIONES,
        'esta_cerrado': esta_cerrado,
        'total_base': total_base, # NUEVO: Total sin descuento
        'monto_descuento': monto_descuento, # NUEVO: Monto exacto descontado
        'codigo_descuento_obj': codigo_descuento_obj, # NUEVO: Objeto de descuento
    }
    
    return render(request, 'core/administrador/order_detail.html', context)



# -----------------------------------------------------------------------------
# GESTIÓN DE DESCUENTOS (ADMIN)
# -----------------------------------------------------------------------------

@login_required(login_url='home') 
@admin_required 
def descuento_list(request):
    """ Muestra todos los códigos de descuento. (READ) """
    descuentos = CodigoDescuento.objects.all().order_by('-es_activo', '-fecha_expiracion')
    context = {'descuentos': descuentos}
    return render(request, 'core/administrador/descuento_list.html', context)

@login_required(login_url='home')
@admin_required
def descuento_create(request):
    """ Añade un nuevo código de descuento. (CREATE) """
    if request.method == 'POST':
        form = CodigoDescuentoForm(request.POST) 
        if form.is_valid():
            form.save()
            messages.success(request, '¡Código de descuento creado exitosamente!')
            return redirect('descuento_list')
        else:
            messages.error(request, 'Error al crear el código. Revisa el formulario.')
    else:
        form = CodigoDescuentoForm()
        
    context = {'form': form}
    return render(request, 'core/administrador/descuento_form.html', context)

@login_required(login_url='home')
@admin_required
def descuento_update(request, pk):
    """ Edita un código de descuento existente. (UPDATE) """
    descuento = get_object_or_404(CodigoDescuento, pk=pk)
    if request.method == 'POST':
        form = CodigoDescuentoForm(request.POST, instance=descuento) 
        if form.is_valid():
            form.save()
            messages.success(request, f'Código "{descuento.codigo}" actualizado exitosamente!')
            return redirect('descuento_list')
        else:
            messages.error(request, 'Error al actualizar. Revisa el formulario.')
    else:
        form = CodigoDescuentoForm(instance=descuento)
        
    context = {'form': form, 'descuento': descuento}
    return render(request, 'core/administrador/descuento_form.html', context)

@login_required(login_url='home')
@admin_required
def descuento_delete(request, pk):
    """ Elimina un código de descuento. (DELETE) """
    descuento = get_object_or_404(CodigoDescuento, pk=pk)
    
    if request.method == 'POST':
        try:
            # Revisa si el descuento fue usado en algún Pedido
            if Pedido.objects.filter(descuento_aplicado=descuento).exists():
                messages.error(request, f'No se puede eliminar el código "{descuento.codigo}" porque está asociado a pedidos ya realizados.')
            else:
                descuento.delete()
                messages.success(request, 'Código de descuento eliminado exitosamente.')
        except Exception as e:
            messages.error(request, f'Hubo un error al eliminar: {e}.')
            
        return redirect('descuento_list')
    
    # Muestra la confirmación (GET)
    context = {'descuento': descuento}
    return render(request, 'core/administrador/descuento_confirm_delete.html', context)



# -----------------------------------------------------------------------------
# GESTIÓN DE PROVEEDORES (ADMIN) - 
# -----------------------------------------------------------------------------

@login_required(login_url='home') 
@admin_required 
def proveedor_list(request):
    """ Muestra todos los proveedores. (READ) """
    proveedores = Proveedor.objects.all().order_by('nombre')
    context = {'proveedores': proveedores}
    # NOTA: Debes crear la plantilla 'core/administrador/proveedor_list.html'
    return render(request, 'core/administrador/proveedor_list.html', context)

@login_required(login_url='home')
@admin_required
def proveedor_create(request):
    """ Añade un nuevo proveedor. (CREATE) """
    if request.method == 'POST':
        form = ProveedorForm(request.POST) 
        if form.is_valid():
            form.save()
            messages.success(request, '¡Proveedor creado exitosamente!')
            return redirect('proveedor_list')
        else:
            messages.error(request, 'Error al crear el proveedor. Revisa el formulario.')
    else:
        form = ProveedorForm()
        
    context = {'form': form}
    # NOTA: Debes crear la plantilla 'core/administrador/proveedor_form.html'
    return render(request, 'core/administrador/proveedor_form.html', context)

@login_required(login_url='home')
@admin_required
def proveedor_update(request, pk):
    """ Edita un proveedor existente. (UPDATE) """
    proveedor = get_object_or_404(Proveedor, pk=pk)
    if request.method == 'POST':
        form = ProveedorForm(request.POST, instance=proveedor) 
        if form.is_valid():
            form.save()
            messages.success(request, f'Proveedor "{proveedor.nombre}" actualizado exitosamente!')
            return redirect('proveedor_list')
        else:
            messages.error(request, 'Error al actualizar. Revisa el formulario.')
    else:
        form = ProveedorForm(instance=proveedor)
        
    context = {'form': form, 'proveedor': proveedor}
    return render(request, 'core/administrador/proveedor_form.html', context)

@login_required(login_url='home')
@admin_required
def proveedor_delete(request, pk):
    """ Elimina un proveedor. (DELETE) """
    proveedor = get_object_or_404(Proveedor, pk=pk)
    
    if request.method == 'POST':
        try:
            # Protección: Revisa si el proveedor tiene productos externos asociados
            if ImportacionProductoExterno.objects.filter(proveedor=proveedor).exists():
                 messages.error(request, f'No se puede eliminar el proveedor "{proveedor.nombre}" porque tiene importaciones asociadas.')
            else:
                proveedor.delete()
                messages.success(request, 'Proveedor eliminado exitosamente.')
        except Exception as e:
            messages.error(request, f'Hubo un error al eliminar: {e}.')
            
        return redirect('proveedor_list')
    
    # Muestra la confirmación (GET)
    context = {'proveedor': proveedor}
    # NOTA: Debes crear la plantilla 'core/administrador/proveedor_confirm_delete.html'
    return render(request, 'core/administrador/proveedor_confirm_delete.html', context)


# --- GESTIÓN DE IMPORTACIÓN EXTERNA (API) ---
@login_required(login_url='home') 
@admin_required 
def importar_productos_proveedor(request):
    """
    Vista que permite seleccionar un proveedor e importa datos de su API,
    creando o actualizando los productos en el inventario.
    """
    class SeleccionarProveedorForm(forms.Form):
        proveedor = forms.ModelChoiceField(
            queryset=Proveedor.objects.all(),
            empty_label="--- Selecciona un Proveedor ---",
            label="Proveedor para Importar",
            widget=forms.Select(attrs={'class': 'form-control'})
        )
    
    form = SeleccionarProveedorForm(request.POST or None)
    # Filtramos la auditoría solo por el proveedor seleccionado, si existe
    importaciones_recientes = ImportacionProductoExterno.objects.all().order_by('-creado_en')[:5]
    
    if request.method == 'POST':
        if form.is_valid():
            proveedor_seleccionado = form.cleaned_data['proveedor']
            api_url = proveedor_seleccionado.api_url 
            
            if not api_url:
                messages.error(request, f'El proveedor "{proveedor_seleccionado.nombre}" no tiene una URL de API configurada.')
                return redirect('importar_productos')

            messages.info(request, f'Conectando a la API de {proveedor_seleccionado.nombre} en: {api_url}...')
            
            try:
                response = requests.get(api_url, timeout=10)
                response.raise_for_status()
                datos_api_externa = response.json()
                productos_a_procesar = datos_api_externa.get('productos', []) 
                
                productos_creados = 0
                productos_actualizados = 0
                
                with transaction.atomic():
                    for item in productos_a_procesar:
                        
                        # 1. Normalizar Marca y Categoría
                        # Usamos 're' para limpiar y estandarizar nombres:
                        marca_nombre_limpio = re.sub(r'\W+', '', item.get('marca_api', 'Desconocida')).strip()
                        categoria_nombre_limpio = re.sub(r'\W+', '', item.get('categoria_api', 'General')).strip()

                        # 2. Obtener/Crear Marca y Categoría
                        marca_obj, created_m = Marca.objects.get_or_create(
                            nombre__iexact=marca_nombre_limpio, 
                            defaults={'nombre': marca_nombre_limpio}
                        )
                        categoria_obj, created_c = Categoria.objects.get_or_create(
                            nombre__iexact=categoria_nombre_limpio,
                            defaults={'nombre': categoria_nombre_limpio}
                        )
                        
                        # 3. Mapeo: Buscamos el producto por su ID externo y proveedor
                        producto, created_p = Producto.objects.update_or_create(
                            # Criterio de búsqueda único: 
                            # Si el producto es externo, lo identificamos por el nombre y el proveedor
                            nombre=item.get('nombre'),
                            proveedor=proveedor_seleccionado,
                            defaults={
                                'descripcion': item.get('origen', 'Stock API') + ' - ID Externo: ' + item.get('external_id', ''),
                                'precio': item.get('precio', 0),
                                'stock': item.get('stock', 0),
                                'genero': 'U', # Asumimos Unisex por defecto si no lo da la API
                                'is_active': (item.get('stock', 0) > 0), # Desactiva si stock es 0
                                'marca': marca_obj,
                                'categoria': categoria_obj,
                            }
                        )
                        
                        # 4. Registrar en Auditoría
                        ImportacionProductoExterno.objects.create(
                            proveedor=proveedor_seleccionado,
                            agregado_por=request.user,
                            id_externo=item.get('external_id', 'N/A'),
                            nombre_producto=producto.nombre,
                            datos_raw=item,
                            agregado_al_stock=True 
                        )
                        
                        if created_p:
                            productos_creados += 1
                        else:
                            productos_actualizados += 1
                        
                messages.success(request, f'Importación exitosa! Creados: {productos_creados}, Actualizados: {productos_actualizados} de {proveedor_seleccionado.nombre}.')
                
            except requests.exceptions.RequestException as e:
                messages.error(request, f'Error de conexión con la API: {e}')
            except Exception as e:
                messages.error(request, f'Error al procesar los datos: {e}. Revisa el formato JSON.')
                
            return redirect('importar_productos')

    context = {
        'form': form,
        'importaciones_recientes': importaciones_recientes,
        'titulo_pagina': 'Importar Productos de API'
    }
    return render(request, 'core/administrador/importar_productos.html', context)


def mock_proveedor_api(request):
    """
    Simula la respuesta JSON de una API externa de un proveedor de calzados.
    """
    # 1. Definimos los datos simulados de los productos
    productos_externos = [
        {
            "external_id": "MOC" + str(datetime.now().microsecond),
            "nombre": "Mocasin Gótico Negro " + datetime.now().strftime("%H%M"),
            "precio": 55000,
            "stock": 10,
            "marca_api": "ShadowStep",
            "categoria_api": "Formal",
            "origen": "API Mock V1"
        },
        {
            "external_id": "MIL" + str(datetime.now().microsecond + 1),
            "nombre": "Militar Grunge Clásico " + datetime.now().strftime("%S"),
            "precio": 89990,
            "stock": 4,
            "marca_api": "IronBoot",
            "categoria_api": "Botas",
            "origen": "API Mock V1"
        },
        {
            "external_id": "ZAP" + str(datetime.now().microsecond + 2),
            "nombre": "Zapatilla Urbana Dark",
            "precio": 35000,
            "stock": 0,
            "marca_api": "ShadowStep",
            "categoria_api": "Urbano",
            "origen": "API Mock V1"
        },
    ]

    # 2. Definimos la estructura completa de la respuesta JSON
    respuesta_api = {
        "timestamp": datetime.now().isoformat(),
        "total_items": len(productos_externos),
        "productos": productos_externos  # Usamos la lista de diccionarios completa
    }

    # 3. Devolvemos el JSON
    return JsonResponse(respuesta_api)


# core/views.py (Fragmento a añadir)

def mock_proveedor_api_2(request):
    """
    Simula la respuesta JSON de un SEGUNDO proveedor (Mock API V2 para Proveedor XYZ Real).
    Esto permite probar el flujo de importación de múltiples fuentes de datos.
    """
    # 1. Definimos datos simulados para el segundo proveedor
    # NOTA: Cambiamos los nombres de productos para distinguirlos de los del Mock 1
    productos_externos_2 = [
        {
            "external_id": "P2_BOT" + str(datetime.now().microsecond),
            "nombre": "Botín Industrial Reforzado (XYZ)", 
            "precio": 95000,
            "stock": 25,
            "marca_api": "HeavyDuty",
            "categoria_api": "Botas",
            "origen": "API Mock V2 (XYZ)"
        },
        {
            "external_id": "P2_DEPO" + str(datetime.now().microsecond + 1),
            "nombre": "Zapatilla Deportiva Retro (XYZ)", 
            "precio": 45990,
            "stock": 12,
            "marca_api": "RunningStar",
            "categoria_api": "Deporte",
            "origen": "API Mock V2 (XYZ)"
        },
    ]

    # 2. Definimos la estructura completa de la respuesta JSON
    respuesta_api = {
        "timestamp": datetime.now().isoformat(),
        "total_items": len(productos_externos_2),
        "productos": productos_externos_2 
    }

    # 3. Devolvemos el JSON
    return JsonResponse(respuesta_api)


# -----------------------------------------------------------------------------
# CRUD DE PRODUCTOS (cliente - vista de tienda)
# -----------------------------------------------------------------------------
@never_cache
@login_required(login_url='home')
@cliente_required
def calzados(request, filtro=None, pk=None): # <-- AÑADIMOS 'pk=None' aquí
    """ 
    Muestra la página de calzados (la tienda).
    Ahora filtra por Género (filtro) o por Marca (pk).
    """
    
    productos = Producto.objects.filter(is_active=True)
    titulo_pagina = "Todos los Calzados"

    # --- 1. FILTRO DE GÉNERO (URL) ---
    if filtro == 'hombre':
        productos = productos.filter(genero__in=['H', 'U']) 
        titulo_pagina = "Calzado de Hombre"
    # ... (tus otros filtros: mujer, unisex, nuevos) ...
    elif filtro == 'mujer':
        productos = productos.filter(genero__in=['M', 'U'])
        titulo_pagina = "Calzado de Mujer"
    elif filtro == 'unisex':
        productos = productos.filter(genero__iexact='U') 
        titulo_pagina = "Calzado Unisex"
    elif filtro == 'nuevos':
        productos = productos.order_by('-creado_en') 
        titulo_pagina = "Nuevos Arribos"
    
    # --- 2. FILTRO POR MARCA (ID de la URL) ---
    if pk:
        # Si se pasó un ID de marca, filtramos por él.
        marca_obj = get_object_or_404(Marca, pk=pk)
        productos = productos.filter(marca=marca_obj)
        titulo_pagina = f"Productos de {marca_obj.nombre}"
    
    # ... (el resto de la lógica de filtros GET, etc.) ...
    
    marcas = Marca.objects.all().order_by('nombre')
    categorias = Categoria.objects.all().order_by('nombre')
    
    marcas_seleccionadas = request.GET.getlist('marca')
    if marcas_seleccionadas:
        productos = productos.filter(marca__id__in=marcas_seleccionadas)

    categorias_seleccionadas = request.GET.getlist('categoria')
    if categorias_seleccionadas:
        productos = productos.filter(categoria__id__in=categorias_seleccionadas)

    precio_min = request.GET.get('precio_min')
    if precio_min:
        try:
            productos = productos.filter(precio__gte=int(precio_min))
        except ValueError:
            pass
    precio_max = request.GET.get('precio_max')
    if precio_max:
        try:
            productos = productos.filter(precio__lte=int(precio_max))
        except ValueError:
            pass

    context = {
        'productos': productos.order_by('-creado_en'),
        'titulo_pagina': titulo_pagina,
        'marcas': marcas,
        'categorias': categorias, 
        'marcas_seleccionadas': marcas_seleccionadas,
        'categorias_seleccionadas': categorias_seleccionadas,
        'precio_min_seleccionado': precio_min, 
        'precio_max_seleccionado': precio_max, 
    }
    return render(request, 'core/calzados.html', context)

@never_cache
@login_required(login_url='home')
@cliente_required
def product_detail(request, pk):
    """
    Muestra la página de detalle para un producto específico.
    Ahora también incluye la lógica de favoritos y comentarios.
    """
    producto = get_object_or_404(Producto, pk=pk, is_active=True)
    comentarios = producto.comentarios.all().order_by('-creado_en')
    
    # --- Lógica de Favoritos ---
    is_favorito = Favorito.objects.filter(user=request.user, producto=producto).exists()

    # --- LÓGICA PARA AÑADIR COMENTARIOS (NUEVO) ---
    
    # 1. Validación: ¿Puede el usuario comentar?
    ha_comprado = False
    ha_comentado = False
    
    if request.user.is_authenticated:
        # Revisa si el usuario ha comprado este producto
        ha_comprado = Pedido.objects.filter(cliente=request.user, detalles__producto=producto).exists()
        
        # Revisa si el usuario ya ha comentado este producto
        ha_comentado = Comentario.objects.filter(user=request.user, producto=producto).exists()

    # El usuario puede comentar SI ha comprado Y NO ha comentado aún
    puede_comentar = ha_comprado and not ha_comentado

    # 2. Manejo del Formulario (si se envía)
    form_comentario = ComentarioForm() # Inicializa el formulario vacío
    if request.method == 'POST' and 'submit_comentario' in request.POST: # Identificador para el form
        if puede_comentar:
            form_comentario = ComentarioForm(request.POST)
            if form_comentario.is_valid():
                # Crea el objeto comentario pero no lo guardes en la BD todavía
                nuevo_comentario = form_comentario.save(commit=False)
                # Asigna el producto y el usuario manualmente
                nuevo_comentario.producto = producto
                nuevo_comentario.user = request.user
                nuevo_comentario.save() # Ahora sí, guárdalo
                
                messages.success(request, '¡Gracias por tu opinión!')
                # Redirige a la misma página para ver el comentario
                return redirect('product_detail', pk=pk)
        else:
            messages.error(request, 'No puedes enviar un comentario.')

    # 3. Prepara el contexto para la plantilla
    context = {
        'producto': producto,
        'is_favorito': is_favorito,
        'comentarios': comentarios,
        'form_comentario': form_comentario, # Pasa el formulario a la plantilla
        'puede_comentar': puede_comentar    # Pasa el 'permiso' a la plantilla
    }
    return render(request, 'core/product_detail.html', context)
# -----------------------------------------------------------------------------
# LÓGICA DE FAVORITOS (LISTA DE DESEOS)
# -----------------------------------------------------------------------------

@login_required(login_url='home')
@cliente_required # Solo los clientes pueden tener favoritos
def add_to_favorites(request, pk):
    """
    Añade un producto a la lista de favoritos del usuario.
    """
    # 1. Busca el producto que se quiere añadir
    producto = get_object_or_404(Producto, pk=pk)
    
    # 2. Busca al usuario (que ya está logueado)
    user = request.user
    
    # 3. Intenta crear el registro 'Favorito'.
    # Usamos get_or_create() para evitar duplicados.
    # Si ya existe, no hace nada. Si no existe, lo crea.
    favorito, created = Favorito.objects.get_or_create(user=user, producto=producto)
    
    if created:
        messages.success(request, f'¡Añadiste "{producto.nombre}" a tus favoritos! ❤️')
    else:
        messages.info(request, f'"{producto.nombre}" ya estaba en tus favoritos.')
        
    # 4. Redirige de vuelta a la página del producto
    return redirect('product_detail', pk=pk)

@login_required(login_url='home')
@cliente_required
def remove_from_favorites(request, pk):
    """
    Quita un producto de la lista de favoritos del usuario.
    """
    producto = get_object_or_404(Producto, pk=pk)
    user = request.user
    
    # Busca el registro 'Favorito' que coincida
    favorito = Favorito.objects.filter(user=user, producto=producto)
    
    if favorito.exists():
        # Si existe, lo borra
        favorito.delete()
        messages.success(request, f'Quitaste "{producto.nombre}" de tus favoritos.')
    
    # Redirige de vuelta a la página del producto
    return redirect('product_detail', pk=pk)

@login_required(login_url='home')
@cliente_required
def favorites_list(request):
    """
    Muestra la lista de productos favoritos del usuario actual.
    """
    # 1. Busca en la tabla Favorito SÓLO los que pertenecen al usuario logueado
    #    y selecciona los productos relacionados para optimizar la consulta.
    favoritos = Favorito.objects.filter(user=request.user).select_related('producto')
    
    # 2. Pasamos la lista de objetos 'Favorito' a la plantilla.
    #    (En la plantilla accederemos a ellos con fav.producto.nombre, etc.)
    context = {
        'favoritos': favoritos
    }
    
    # 3. Renderizamos una NUEVA plantilla que crearemos en el siguiente paso
    return render(request, 'core/favorites_list.html', context)

@never_cache
@login_required(login_url='home')
@cliente_required
def order_history(request):
    """
    Muestra la lista de pedidos (historial de compras) del usuario actual,
    calculando el desglose de descuentos para cada pedido.
    """
    # 1. Busca todos los pedidos del cliente
    pedidos_queryset = Pedido.objects.filter(cliente=request.user).order_by('-fecha_pedido').prefetch_related('detalles__producto')
    
    pedidos_con_desglose = []
    
    for pedido in pedidos_queryset:
        # 2. Calcular el total base (sin descuento) para este pedido
        total_base = sum(detalle.cantidad * detalle.precio_unitario for detalle in pedido.detalles.all())
        
        monto_descuento = 0
        
        # 3. Calcular el monto de descuento si aplica
        if pedido.descuento_aplicado:
            porcentaje = pedido.descuento_aplicado.porcentaje_descuento / 100
            monto_descuento = int(total_base * porcentaje)

        # 4. Adjuntar los datos de desglose al objeto pedido
        pedido.total_base = total_base
        pedido.monto_descuento = monto_descuento
        
        pedidos_con_desglose.append(pedido)
    
    context = {
        'pedidos': pedidos_con_desglose # Ahora tiene los atributos extra
    }
    
    return render(request, 'core/order_history.html', context)
# -----------------------------------------------------------------------------
# LÓGICA DEL CARRITO DE COMPRAS
# -----------------------------------------------------------------------------
# Añadir al carrito
@login_required(login_url='home')
def add_to_cart(request, pk):
    """
    Añade un producto al carrito de compras (guardado en la sesión).
    Ahora acepta GET (para 1 unidad) y POST (para N unidades).
    """
    producto = get_object_or_404(Producto, pk=pk)
    cantidad = 1 

    # Si es POST, obtenemos la cantidad del formulario
    if request.method == 'POST':
        cantidad = int(request.POST.get('cantidad', 1))
    
    # 3. Obtiene el carrito de la sesión (o un diccionario vacío si no existe)
    carrito = request.session.get('carrito', {})
    
    # 4. Añade/Actualiza el producto en el diccionario del carrito
    producto_id_str = str(producto.id)
    
    if producto_id_str in carrito:
        carrito[producto_id_str] += cantidad
    else:
        carrito[producto_id_str] = cantidad
    
    # 5. Guarda el carrito actualizado en la sesión
    request.session['carrito'] = carrito
    
    messages.success(request, f'¡Añadido! {cantidad} x "{producto.nombre}" al carrito.')
    
    # 6. Redirige de vuelta a la página de "Calzados"
    # (Redirigir a "Calzados" es mejor experiencia que recargar la misma página)
    return redirect('calzados')


# Mostrar el carrito
@login_required(login_url='home')
@cliente_required # ¡Protegemos la vista del carrito!
def cart_detail(request):
    """
    Vista para mostrar el carrito de compras. (READ)
    """
    # 1. Obtenemos el carrito de la sesión
    carrito = request.session.get('carrito', {})
    
    items_del_carrito = [] # Lista para guardar los productos con sus detalles
    total_carrito = 0

    # 2. Iteramos sobre el carrito (IDs y cantidades)
    for producto_id, cantidad in carrito.items():
        try:
            # 3. Buscamos el producto en la BD
            producto = Producto.objects.get(pk=producto_id)
            
            # 4. Calculamos el subtotal
            subtotal = producto.precio * cantidad
            
            # 5. Añadimos los detalles a nuestra lista
            items_del_carrito.append({
                'producto': producto,
                'cantidad': cantidad,
                'subtotal': subtotal
            })
            
            # 6. Sumamos al total general
            total_carrito += subtotal
            
        except Producto.DoesNotExist:
            # (Si por alguna razón un producto en el carrito ya no existe, 
            #  podríamos borrarlo de la sesión, pero por ahora lo ignoramos)
            messages.error(request, f"Un producto en tu carrito (ID: {producto_id}) ya no está disponible.")
            pass 

    # 7. Preparamos el contexto para la plantilla
    context = {
        'items_del_carrito': items_del_carrito,
        'total_carrito': total_carrito
    }
    
    return render(request, 'core/cart.html', context)

#eliminar del carrito
@login_required(login_url='home')
def remove_from_cart(request, pk):
    """
    Quita un producto del carrito de compras (guardado en la sesión).
    """
    # 1. Obtenemos el producto (solo para confirmar que existe, aunque no es 100% necesario)
    producto = get_object_or_404(Producto, pk=pk)
    
    # 2. Obtenemos el carrito de la sesión
    carrito = request.session.get('carrito', {})
    
    # 3. Convertimos el ID a string (porque así lo guardamos)
    producto_id_str = str(producto.id)
    
    # 4. Verificamos si el producto está en el carrito y lo borramos
    if producto_id_str in carrito:
        del carrito[producto_id_str]
        messages.success(request, f'¡Quitaste "{producto.nombre}" del carrito!')
    
    # 5. Guardamos la sesión actualizada
    request.session['carrito'] = carrito
    
    # 6. Redirigimos de vuelta a la página del carrito
    return redirect('cart')

# Actualizar cantidad en el carrito
@login_required(login_url='home')
def update_cart(request, pk):
    """
    Actualiza la cantidad de un producto en el carrito.
    """
    producto = get_object_or_404(Producto, pk=pk)
    carrito = request.session.get('carrito', {})
    producto_id_str = str(producto.id)

    if request.method == 'POST':
        # 1. Obtener la nueva cantidad del formulario
        try:
            cantidad = int(request.POST.get('cantidad'))
        except (ValueError, TypeError):
            messages.error(request, 'Cantidad inválida.')
            return redirect('cart')

        if producto_id_str in carrito:
            # 2. Validar la cantidad
            if cantidad <= 0:
                # Si la cantidad es 0 o menos, elimina el item
                del carrito[producto_id_str]
                messages.success(request, f'Quitaste "{producto.nombre}" del carrito.')
            elif cantidad > producto.stock:
                # Si pide más que el stock, avisa y no hace nada
                messages.error(request, f'No puedes añadir más de {producto.stock} unidades de "{producto.nombre}".')
            else:
                # 3. Si todo es válido, actualiza la cantidad
                carrito[producto_id_str] = cantidad
                messages.success(request, f'Actualizaste la cantidad de "{producto.nombre}".')
            
            request.session['carrito'] = carrito
        
    # 4. Redirige siempre de vuelta al carrito
    return redirect('cart')

@never_cache
@login_required(login_url='home')
@cliente_required
def checkout(request):
    """
    Vista para finalizar la compra (Checkout).
    Añade persistencia del ID de descuento para PayPal.
    """
    
    # [Validación de Perfil, etc.]
    try:
        user_profile = request.user.profile
    except UserProfile.DoesNotExist:
        messages.error(request, 'Tu perfil de usuario está incompleto. Por favor, ve a "Mi Perfil" y añade tu dirección y teléfono.')
        return redirect('cart') 
    except Exception as e:
        messages.error(request, f'Error al cargar tu perfil: {e}')
        return redirect('cart')

    # 1. Obtención y Recálculo del Carrito
    carrito = request.session.get('carrito', {})
    items_del_carrito = []
    total_carrito = 0
    
    if not carrito:
        messages.error(request, "Tu carrito está vacío. Añade productos para pagar.")
        return redirect('calzados')
        
    for producto_id, cantidad in carrito.items():
        try:
            producto = Producto.objects.get(pk=producto_id)
            if cantidad > producto.stock:
                messages.error(request, f'¡Error de stock! No quedan {cantidad} unidades de "{producto.nombre}". Quedan {producto.stock}.')
                return redirect('cart')
            subtotal = producto.precio * cantidad
            items_del_carrito.append({'producto': producto, 'cantidad': cantidad, 'subtotal': subtotal})
            total_carrito += subtotal
        except Producto.DoesNotExist:
            messages.error(request, f"Un producto en tu carrito (ID: {producto_id}) ya no existe.")
            return redirect('cart')
            
    # --- INICIALIZACIÓN Y SINCRONIZACIÓN DE SESIONES ---
    total_final = total_carrito 
    monto_descuento = 0
    descuento_aplicado = None 

    # Limpiamos el ID de descuento de la sesión antes de revalidar
    request.session.pop('descuento_id_aplicado', None) 
    # ----------------------------------------------------
            
    # --- LÓGICA DE DESCUENTO ---
    codigo_input = request.POST.get('codigo_descuento') or request.session.get('codigo_descuento_session')
    
    if codigo_input:
        try:
            descuento_obj = CodigoDescuento.objects.get(
                codigo__iexact=codigo_input, 
                es_activo=True,
                fecha_expiracion__gte=datetime.now().date() if CodigoDescuento.fecha_expiracion else None
            )
            
            monto_descuento = int(total_carrito * (descuento_obj.porcentaje_descuento / 100))
            total_final = total_carrito - monto_descuento 
            descuento_aplicado = descuento_obj 
            
            # 🔑 CLAVE: GUARDAMOS EL ID DEL OBJETO DESCUENTO PARA RECUPERARLO EN PAYPAL
            request.session['descuento_id_aplicado'] = descuento_obj.id
            request.session['codigo_descuento_session'] = codigo_input 
            
        except CodigoDescuento.DoesNotExist:
            messages.warning(request, f'El código "{codigo_input}" no es válido, está inactivo o ha expirado.')
            if 'codigo_descuento_session' in request.session:
                del request.session['codigo_descuento_session']
    
    elif 'codigo_descuento_session' in request.session:
        # Si no hay input pero había código en sesión, lo limpiamos (o podríamos re-validarlo si fuera necesario)
        del request.session['codigo_descuento_session']


    # 3. Manejar el envío del formulario (Confirmar Compra SIN PAYPAL)
    if request.method == 'POST' and 'confirmar_compra' in request.POST: 
             
        try:
            with transaction.atomic():
                # a. Crear el Pedido (Guardamos el descuento_aplicado)
                pedido = Pedido.objects.create(
                    cliente=request.user,
                    total=total_final, 
                    estado='PAGADO', 
                    descuento_aplicado=descuento_aplicado # <-- Usa el objeto O None
                )
                
                # b. Creación de detalles, descuento de stock, etc.
                for item in items_del_carrito:
                    producto = item['producto']
                    cantidad = item['cantidad']
                    DetallePedido.objects.create(
                        pedido=pedido,
                        producto=producto,
                        cantidad=cantidad,
                        precio_unitario=producto.precio
                    )
                    producto.stock -= cantidad
                    producto.save()

                # d. Limpiar sesiones manuales
                del request.session['carrito']
                if 'codigo_descuento_session' in request.session: del request.session['codigo_descuento_session']
                if 'descuento_id_aplicado' in request.session: del request.session['descuento_id_aplicado'] # Limpiamos el ID
                request.session.modified = True
                
                messages.success(request, f'¡Compra exitosa! Tu pedido N°{pedido.id} está en preparación.')
                return redirect('order_success', pk=pedido.id)

        except Exception as e:
            messages.error(request, f'Hubo un error al procesar tu pedido: {e}')
            return redirect('checkout')

    # 4. Asignar sesión final para PayPal y Contexto
    request.session['final_amount_for_paypal'] = total_final 
    
    context = {
        'items_del_carrito': items_del_carrito,
        'total_carrito': total_carrito, 
        'monto_descuento': monto_descuento, 
        'total_final': total_final, 
        'codigo_aplicado': codigo_input, 
        'user_profile': user_profile 
    }
    return render(request, 'core/checkout.html', context)

@never_cache
@login_required(login_url='home')
@cliente_required
def order_success(request, pk): # <-- ACEPTA EL ID (pk)
    """ Muestra el resumen del último pedido realizado por el usuario. """
    try:
        # Recuperamos el pedido específico
        pedido = get_object_or_404(Pedido.objects.select_related('descuento_aplicado'), pk=pk)
        
        # Seguridad: Solo el dueño puede ver esta página
        if pedido.cliente != request.user:
            messages.error(request, "Acceso no autorizado.")
            return redirect('index')

        detalles = DetallePedido.objects.filter(pedido=pedido)

        # Calculamos el total antes de descuento para mostrar el desglose
        total_base = sum(item.precio_unitario * item.cantidad for item in detalles)
        
        monto_descuento = 0
        codigo_descuento = None
        
        if pedido.descuento_aplicado:
            codigo_descuento = pedido.descuento_aplicado
            porcentaje = codigo_descuento.porcentaje_descuento / 100
            monto_descuento = int(total_base * porcentaje) # Calculado aquí para el desglose

        context = {
            'pedido': pedido,
            'detalles': detalles,
            'total_base': total_base,
            'monto_descuento': monto_descuento,
            'codigo_descuento': codigo_descuento,
        }
        
        return render(request, 'core/order_success.html', context)
        
    except Exception as e:
        messages.error(request, f"Error al cargar el resumen del pedido: {e}")
        return redirect('index')



# -----------------------------------------------------------------------------
# VISTA PARA EXPORTAR VENTAS A EXCEL (¡ACTUALIZADA!)
# -----------------------------------------------------------------------------
@login_required(login_url='home') 
@admin_required 
def exportar_ventas_excel(request):
    """
    Genera un reporte en Excel con el detalle de todos los pedidos
    que han sido COMPLETADOS.
    ¡Ahora incluye RUT, Nombre y Apellido del cliente!
    """
    
    # 1. Obtenemos los datos (Añadimos 'pedido__cliente__profile' a la consulta)
    detalles_completados = DetallePedido.objects.filter(pedido__estado='COMPLETADO').select_related(
        'pedido', 
        'pedido__cliente', 
        'pedido__cliente__profile', # <-- ¡NUEVO! Para obtener el RUT
        'producto', 
        'producto__marca', 
        'producto__categoria'
    )
    
    # 2. Creamos el libro de Excel
    wb = Workbook()
    ws = wb.active
    ws.title = "Reporte de Ventas"

    # 3. Definimos los Títulos (Cabeceras) - ¡ACTUALIZADOS!
    headers = [
        'ID Pedido', 
        'Fecha', 
        'Estado', 
        'Cliente (Username)',
        'Cliente (Nombre)',     # <-- ¡NUEVO!
        'Cliente (Apellido)',   # <-- ¡NUEVO!
        'Cliente (RUT)',        # <-- ¡NUEVO!
        'Producto', 
        'Marca', 
        'Categoría', 
        'Cantidad', 
        'Precio Unitario', 
        'Subtotal'
    ]
    ws.append(headers)
    
    bold_font = Font(bold=True)
    for cell in ws[1]:
        cell.font = bold_font

    # 4. Añadimos los datos (fila por fila) - ¡ACTUALIZADOS!
    for detalle in detalles_completados:
        subtotal = detalle.cantidad * detalle.precio_unitario
        
        # Obtenemos el perfil (con try/except por si algún usuario no tiene perfil)
        try:
            rut_cliente = detalle.pedido.cliente.profile.rut
        except UserProfile.DoesNotExist:
            rut_cliente = "Sin Perfil"

        row = [
            detalle.pedido.id,
            detalle.pedido.fecha_pedido.strftime('%Y-%m-%d %H:%M'), 
            detalle.pedido.get_estado_display(), 
            detalle.pedido.cliente.username,
            detalle.pedido.cliente.first_name, # <-- ¡NUEVO!
            detalle.pedido.cliente.last_name,  # <-- ¡NUEVO!
            rut_cliente,                       # <-- ¡NUEVO!
            detalle.producto.nombre,
            detalle.producto.marca.nombre,
            detalle.producto.categoria.nombre,
            detalle.cantidad,
            detalle.precio_unitario,
            subtotal
        ]
        ws.append(row)

    # 5. Ajustar el ancho de las columnas
    ws.column_dimensions['B'].width = 20 # Fecha
    ws.column_dimensions['D'].width = 15 # Cliente Username
    ws.column_dimensions['E'].width = 20 # Cliente Nombre
    ws.column_dimensions['F'].width = 20 # Cliente Apellido
    ws.column_dimensions['G'].width = 12 # Cliente RUT
    ws.column_dimensions['H'].width = 30 # Producto
    ws.column_dimensions['I'].width = 15 # Marca
    ws.column_dimensions['J'].width = 15 # Categoría
    ws.column_dimensions['L'].width = 15 # Precio
    ws.column_dimensions['M'].width = 15 # Subtotal

    # 6. Preparamos la respuesta HTTP
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    fecha_hoy = datetime.now().strftime('%Y-%m-%d')
    response['Content-Disposition'] = f'attachment; filename="reporte_ventas_stepback_{fecha_hoy}.xlsx"'
    
    # 7. Guardamos el libro de Excel en la respuesta
    wb.save(response)
    
    return response


# -----------------------------------------------------------------------------
# PAYPAL INTEGRATION
# -----------------------------------------------------------------------------
def convertir_clp_a_usd(monto_clp):
    """
    Convierte CLP a USD usando la tasa fija de settings.
    NOTA: Utiliza un valor de respaldo si la configuración no está disponible.
    """
    try:
        tasa = settings.USD_TO_CLP_RATE
    except AttributeError:
        # Tasa de respaldo si no se encuentra en settings.py
        tasa = 950  
        
    # Aseguramos que el monto sea un Decimal o float para la división
    monto_clp = float(monto_clp)
    monto_usd = monto_clp / tasa
    
    # Redondeamos a dos decimales, crucial para PayPal
    return round(monto_usd, 2)


# --- FUNCIÓN CREATE PAYPAL PAYMENT MODIFICADA ---

# core/views.py (Función create_paypal_payment)

@login_required(login_url='home')
@cliente_required
def create_paypal_payment(request):
    """
    Crea un pago de PayPal usando el total final (con descuento) y redirige.
    """
    if request.method == 'POST':
        print("\n--- INICIO: CREATE PAYPAL PAYMENT ---")
        try:
            # 1. Obtener el total final (en CLP)
            final_amount_clp = float(request.session.get('final_amount_for_paypal', 0))
            
            # 2. Convertir CLP a USD y formatear a string con 2 decimales
            final_amount_usd = convertir_clp_a_usd(final_amount_clp)
            final_amount_str = "{:.2f}".format(final_amount_usd) 

            print(f"DEBUG: Monto Final (CLP): {final_amount_clp}")
            print(f"DEBUG: Monto para PayPal (String): {final_amount_str}")
            
            if final_amount_usd <= 0.01:
                print("ERROR: Monto final es cero o muy bajo. Redirigiendo a payment_error.")
                messages.error(request, "El total a pagar debe ser mayor a cero.")
                return redirect('payment_error')
                
            carrito_backup = request.session.get('carrito', {})

            # 3. Generar URLs de Redirección (Forzando HTTPS)
            return_url_base = request.build_absolute_uri(reverse('execute_paypal_payment'))
            cancel_url_base = request.build_absolute_uri(reverse('payment_cancelled'))
            
            return_url_https = return_url_base.replace('http:', 'https:')
            cancel_url_https = cancel_url_base.replace('http:', 'https:')
            
            print(f"DEBUG: Return URL (HTTPS): {return_url_https}")
            
            # 4. Crear payment de PayPal
            payment = paypalrestsdk.Payment({
                "intent": "sale",
                "payer": {"payment_method": "paypal"},
                "redirect_urls": {
                    "return_url": return_url_https,
                    "cancel_url": cancel_url_https
                },
                "transactions": [{
                    "amount": {"total": final_amount_str, "currency": "USD"},
                    "description": f"Compra N°{request.user.id} en STEPBACK - Calzados",
                }]
            })
            
            if payment.create():
                print(f"DEBUG: Pago Creado en PayPal. ID: {payment.id}")
                
                # Guardar datos necesarios en la sesión para la ejecución
                request.session['paypal_payment_id'] = payment.id
                request.session['cart_backup'] = carrito_backup
                request.session['cart_final_total'] = final_amount_clp # Guardamos el CLP original
                # NOTA: descuento_id_aplicado ya está en la sesión si fue aplicado en checkout.
                
                # Redirigir a PayPal
                for link in payment.links:
                    if link.rel == "approval_url":
                        print(f"DEBUG: Redireccionando a: {link.href}")
                        print("--- FIN: CREATE PAYPAL PAYMENT ---\n")
                        return redirect(link.href)
            else:
                error_msg = payment.error or "Error desconocido al crear el pago."
                print(f"ERROR PAYPAL: Falló payment.create(). Mensaje: {error_msg}")
                messages.error(request, f'Error al crear el pago de PayPal: {error_msg}')
                return redirect('payment_error')
                
        except Exception as e:
            print(f"ERROR CRÍTICO: Excepción durante el proceso de pago: {str(e)}")
            messages.error(request, f'Error CRÍTICO al procesar el pago: {str(e)}')
            return redirect('payment_error')
    
    return redirect('checkout')
# core/views.py (Función execute_paypal_payment COMPLETA Y CORREGIDA)

@csrf_exempt
@login_required(login_url='home')
def execute_paypal_payment(request):
    """
    Ejecuta el pago de PayPal después de que el usuario autoriza y procesa el pedido.
    Recupera el objeto de descuento de la sesión para asociarlo al pedido final.
    """
    print("\n--- INICIO: EXECUTE PAYPAL PAYMENT ---")
    
    # Imports necesarios dentro del ámbito si no están arriba (revisar imports globales)
    from django.db import transaction
    from .models import Pedido, Producto, DetallePedido, CodigoDescuento 
    
    payment_id = request.session.get('paypal_payment_id')
    payer_id = request.GET.get('PayerID')
    
    print(f"DEBUG: Payment ID de Sesión: {payment_id}")
    print(f"DEBUG: Payer ID de URL: {payer_id}")
    
    if not payment_id or not payer_id:
        print("ERROR: Faltan IDs (payment_id o payer_id).")
        messages.error(request, 'No se pudo procesar el pago. Faltan credenciales.')
        return redirect('payment_error')
    
    try:
        # Aquí se intenta ejecutar el pago
        payment = paypalrestsdk.Payment.find(payment_id)
        
        if payment.execute({"payer_id": payer_id}):
            print("DEBUG: Pago ejecutado exitosamente en PayPal.")
            
            carrito = request.session.get('cart_backup', {})
            total_final = request.session.get('cart_final_total', 0)
            
            # --- 1. LÓGICA DE RECUPERACIÓN DEL DESCUENTO DE LA SESIÓN (CRÍTICO) ---
            descuento_obj_final = None
            descuento_id = request.session.get('descuento_id_aplicado') 

            if descuento_id:
                try:
                    # Intentamos obtener el objeto de descuento usando el ID guardado en la sesión
                    descuento_obj_final = CodigoDescuento.objects.get(pk=descuento_id)
                    print(f"DEBUG: Descuento recuperado de sesión: {descuento_obj_final.codigo}")
                except CodigoDescuento.DoesNotExist:
                    print("ADVERTENCIA: ID de descuento en sesión no válido o expiró.")
                    pass 
            # -----------------------------------------------------------------

            try:
                with transaction.atomic():
                    
                    # 2. CREACIÓN DEL PEDIDO (Asignando el objeto de descuento)
                    pedido = Pedido.objects.create(
                        cliente=request.user,
                        total=total_final,
                        estado='PAGADO',
                        descuento_aplicado=descuento_obj_final, # <-- ¡SOLUCIÓN AL BUG N/A!
                    )
                    
                    # 3. CREACIÓN DE DETALLE Y DESCUENTO DE STOCK
                    for producto_id, cantidad in carrito.items():
                        producto = Producto.objects.get(pk=int(producto_id)) 
                        DetallePedido.objects.create(
                            pedido=pedido,
                            producto=producto,
                            cantidad=cantidad,
                            precio_unitario=producto.precio
                        )
                        producto.stock -= cantidad
                        producto.save()
                    
                    # 4. LIMPIEZA DE SESIONES
                    if 'carrito' in request.session: del request.session['carrito']
                    if 'cart_backup' in request.session: del request.session['cart_backup']
                    if 'cart_final_total' in request.session: del request.session['cart_final_total']
                    if 'paypal_payment_id' in request.session: del request.session['paypal_payment_id']
                    if 'descuento_id_aplicado' in request.session: del request.session['descuento_id_aplicado'] # Limpiar ID
                    
                    request.session.modified = True
                    
                    print(f"DEBUG: Pedido N°{pedido.id} guardado y stock descontado.")
                    print("--- FIN: EXECUTE PAYPAL PAYMENT ---\n")
                    messages.success(request, f'¡Pago exitoso! Tu pedido N°{pedido.id} está en preparación.')
                    return redirect('order_success', pk=pedido.id) 

            except Exception as e:
                print(f"ERROR TRANSACCIÓN: Falló la creación/guardado del pedido: {str(e)}")
                messages.error(request, f'Error CRÍTICO al guardar el pedido: {str(e)}. Contacte a soporte.')
                return redirect('payment_error')
        else:
            print(f"ERROR PAYPAL: Falló payment.execute(). Mensaje: {payment.error}")
            messages.error(request, f'Error al ejecutar el pago: {payment.error}')
            return redirect('payment_error')
            
    except Exception as e:
        print(f"ERROR CRÍTICO: Excepción durante la ejecución del pago: {str(e)}")
        messages.error(request, f'Error al procesar el pago: {str(e)}')
        return redirect('payment_error')

@login_required(login_url='home')
def payment_cancelled(request):
    """
    Vista cuando el usuario cancela el pago en PayPal. Restaura el carrito.
    """
    # Restaurar carrito desde el backup si existe
    if 'cart_backup' in request.session:
        request.session['carrito'] = request.session['cart_backup']
        del request.session['cart_backup']
    
    # Limpiar otras sesiones de PayPal
    if 'cart_final_total' in request.session: del request.session['cart_final_total']
    if 'paypal_payment_id' in request.session: del request.session['paypal_payment_id']
    
    messages.warning(request, 'El pago fue cancelado. Tu carrito ha sido restaurado.')
    return render(request, 'core/payment_cancelled.html')

@login_required(login_url='home')
def payment_error(request):
    """
    Vista cuando hay un error inesperado en el proceso de pago.
    """
    # Limpiar sesiones de PayPal
    if 'cart_backup' in request.session: del request.session['cart_backup']
    if 'cart_final_total' in request.session: del request.session['cart_final_total']
    if 'paypal_payment_id' in request.session: del request.session['paypal_payment_id']
    
    messages.error(request, 'Hubo un error al procesar tu pago. Por favor, intenta nuevamente.')
    return render(request, 'core/payment_error.html')

# -----------------------------------------------------------------------------
# VISTAS ESTÁTICAS (Para que los enlaces del template no se rompan)
# -----------------------------------------------------------------------------

def aboutus(request):
    """ Muestra la página aboutus.html """
    return render(request, 'core/aboutus.html', {})

def services(request):
    """ Muestra la página services.html """
    return render(request, 'core/services.html', {})

def team(request):
    """ Muestra la página team.html """
    return render(request, 'core/team.html', {})

def testimonial(request):
    """ Muestra la página testimonial.html """
    return render(request, 'core/testimonial.html', {})

def contact(request):
    """ Muestra la página contact.html """
    return render(request, 'core/contact.html', {})

def cart(request):
    """ Muestra la página cart.html """
    return render(request, 'core/cart.html', {})
