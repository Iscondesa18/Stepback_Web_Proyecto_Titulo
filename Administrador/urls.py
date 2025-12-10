"""
URL configuration for Administrador project.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings             # Importar settings
from django.conf.urls.static import static # Importar static
from django.contrib.auth import views as auth_views # Para el logout

urlpatterns = [
    # 1. Panel de Admin de Django
    path('admin/', admin.site.urls),

    # 2. URL de Logout (usa la vista incorporada de Django)
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # 3. Incluye TODAS las URLs de tu aplicación 'core'
    # (Esto maneja '', '/register/', '/calzados/', '/dashboard/', etc.)
    path('', include('core.urls')),

]

# --- Configuración para servir archivos MEDIA (imágenes de productos) en DESARROLLO ---
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)