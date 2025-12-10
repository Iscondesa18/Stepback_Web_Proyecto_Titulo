from django.urls import path
from . import views  

urlpatterns = [
    # --- Autenticación ---
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),

    # --- Cliente (Tienda) ---
    path('index/', views.index, name='index'), 
    path('perfil/', views.perfil, name='perfil'),
    
    # --- ¡ESTE ES EL ORDEN CORRECTO! ---
    # 1. Detalle (int:pk) - La más específica va PRIMERO
    path('calzados/<int:pk>/', views.product_detail, name='product_detail'), 
    
    # 2. Filtro (str:filtro) - La genérica va DESPUÉS
    path('calzados/<str:filtro>/', views.calzados, name='calzados_filtro'), 
    path('calzados/marca/<int:pk>/', views.calzados, name='calzados_por_marca'),
    # 3. Lista Completa (sin nada) - La más genérica va AL FINAL
    path('calzados/', views.calzados, name='calzados'), 
    # --- FIN DEL ORDEN CORRECTO ---

    # --- Cliente (Estáticas) ---
    path('contact/', views.contact, name='contact'),

    # --- Carrito ---
    path('carrito/anadir/<int:pk>/', views.add_to_cart, name='add_to_cart'),
    path('carrito/', views.cart_detail, name='cart'),
    path('carrito/quitar/<int:pk>/', views.remove_from_cart, name='remove_from_cart'),
    path('carrito/actualizar/<int:pk>/', views.update_cart, name='update_cart'),

    # --- Checkout ---
    path('checkout/', views.checkout, name='checkout'),
    path('pedido/exito/<int:pk>/', views.order_success, name='order_success'),
    path('pedido/pdf/<int:pk>/', views.generar_boleta_pdf, name='generar_boleta_pdf'),
    
    # --- PayPal ---
    path('create-paypal-payment/', views.create_paypal_payment, name='create_paypal_payment'),
    path('execute-paypal-payment/', views.execute_paypal_payment, name='execute_paypal_payment'),
    path('payment-cancelled/', views.payment_cancelled, name='payment_cancelled'), # <--- ¡EXISTE!
    path('payment-error/', views.payment_error, name='payment_error'),
    # --- Favoritos ---
    path('favoritos/anadir/<int:pk>/', views.add_to_favorites, name='add_to_favorites'),
    path('favoritos/quitar/<int:pk>/', views.remove_from_favorites, name='remove_from_favorites'),
    path('favoritos/', views.favorites_list, name='favorites_list'),
    path('mis-pedidos/', views.order_history, name='order_history'),

    # --- Administrador ---
    path('dashboard/', views.admin_dashboard, name='administrador'),

    path('dashboard/productos/', views.product_list, name='product_list'),
    path('dashboard/productos/nuevo/', views.product_create, name='product_create'),
    path('dashboard/productos/editar/<int:pk>/', views.product_update, name='product_update'),
    path('dashboard/productos/eliminar/<int:pk>/', views.product_delete, name='product_delete'),

    path('dashboard/marcas/', views.marca_list, name='marca_list'),
    path('dashboard/marcas/nuevo/', views.marca_create, name='marca_create'),
    path('dashboard/marcas/editar/<int:pk>/', views.marca_update, name='marca_update'),
    path('dashboard/marcas/eliminar/<int:pk>/', views.marca_delete, name='marca_delete'),

    path('dashboard/categorias/', views.categoria_list, name='categoria_list'),
    path('dashboard/categorias/nuevo/', views.categoria_create, name='categoria_create'),
    path('dashboard/categorias/editar/<int:pk>/', views.categoria_update, name='categoria_update'),
    path('dashboard/categorias/eliminar/<int:pk>/', views.categoria_delete, name='categoria_delete'),

    path('dashboard/descuentos/', views.descuento_list, name='descuento_list'),
    path('dashboard/descuentos/nuevo/', views.descuento_create, name='descuento_create'),
    path('dashboard/descuentos/editar/<int:pk>/', views.descuento_update, name='descuento_update'),
    path('dashboard/descuentos/eliminar/<int:pk>/', views.descuento_delete, name='descuento_delete'),

    path('dashboard/proveedores/', views.proveedor_list, name='proveedor_list'),
    path('dashboard/proveedores/nuevo/', views.proveedor_create, name='proveedor_create'),
    path('dashboard/proveedores/editar/<int:pk>/', views.proveedor_update, name='proveedor_update'),
    path('dashboard/proveedores/eliminar/<int:pk>/', views.proveedor_delete, name='proveedor_delete'),
    path('dashboard/importar-api/', views.importar_productos_proveedor, name='importar_productos'),
    path('api/proveedor/mock/', views.mock_proveedor_api, name='mock_proveedor_api_endpoint'),
    path('api/proveedor/xyz-real/', views.mock_proveedor_api_2, name='mock_proveedor_xyz_real'),

    path('dashboard/pedidos/', views.order_list, name='order_list'),
    path('dashboard/pedidos/<int:pk>/', views.order_detail, name='order_detail'),
    path('dashboard/exportar-ventas/', views.exportar_ventas_excel, name='exportar_ventas_excel'),
]