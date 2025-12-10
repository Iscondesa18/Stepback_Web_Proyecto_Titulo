"""
Django settings for Administrador project.
"""

from datetime import timedelta
import os
from pathlib import Path
from dotenv import load_dotenv
import paypalrestsdk
from django.conf import settings

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
SECRET_KEY = 'django-insecure-kwa6(qfog$_6-wp!!a2s712066l2w4^hi651i!@08x@dt$d8zd' 
DEBUG = True
ALLOWED_HOSTS = ['127.0.0.1', 'localhost', 'nonclaimable-caylee-nonmaliciously.ngrok-free.dev']

# Application definition
INSTALLED_APPS = [
    'admin_interface', # Para el tema del admin
    'colorfield', # Para el tema del admin
    'django.contrib.admin', 
    'django.contrib.auth', 
    'django.contrib.contenttypes', 
    'django.contrib.sessions', 
    'django.contrib.messages', 
    'django.contrib.staticfiles', 
    'core', # Tu app principal
    'crispy_forms', 
    'crispy_bootstrap4', # Para Bootstrap 4
    'rest_framework', # Para APIs 
    'captcha', # Para captcha simple
    'django_recaptcha', # Para reCAPTCHA de Google
    'axes', # Para seguridad de login
    'cloudinary', # Para manejo de imágenes 
    'django.contrib.humanize', # Para humanizar números en plantillas
]

#--------------------------CONFIGURACION AXES-----------------------
AUTHENTICATION_BACKENDS = [
    'axes.backends.AxesStandaloneBackend',
    'django.contrib.auth.backends.ModelBackend',
]

AXES_FAILURE_LIMIT = 3
AXES_COOLOFF_TIME = timedelta(minutes=1)
AXES_LOCKOUT_URL = '/' 
AXES_RESET_ON_SUCCESS = True

# CONFIGURACION DEL RECAPTCHA (Necesitarás claves si lo usas)
RECAPTCHA_PUBLIC_KEY = 'TU_CLAVE_PUBLICA_RECAPTCHA' 
RECAPTCHA_PRIVATE_KEY = 'TU_CLAVE_PRIVADA_RECAPTCHA' 

CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap4" 
CRISPY_TEMPLATE_PACK = "bootstrap4"

# CONFIGURACIÓN DE SEGURIDAD SSL/PAYPAL (CRÍTICO PARA LOCALHOST)
# Esto le dice a Django que, aunque estemos en HTTP, construya las URLs como HTTPS.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True
# Si necesitas probar cookies, desactiva temporalmente las siguientes:
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
# ------------------------------------------------------------

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'axes.middleware.AxesMiddleware', # Middleware de Axes
]

ROOT_URLCONF = 'Administrador.urls'


TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')], 
        'APP_DIRS': True, 
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                # Agregar context processor para PayPal (opcional, si existe)
                'core.context_processors.paypal_settings',
            ],
        },
    },
]

WSGI_APPLICATION = 'Administrador.wsgi.application'

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',},
]


# Internationalization
LANGUAGE_CODE = 'es-cl'
TIME_ZONE = 'America/Santiago' 
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = 'static/'
STATICFILES_DIRS = [
    os.path.join(BASE_DIR, 'core/static'),
]
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles') 

# Media files
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# Default primary key
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Mensajes
MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"

# Login / Logout
LOGIN_REDIRECT_URL = 'index' 
LOGOUT_REDIRECT_URL = 'home'

#-----------------------------------------------------------------------------
# CONFIGURACIÓN PAYPAL FINAL Y ÚNICA (Corregido y Consolidado)
#-----------------------------------------------------------------------------
USD_TO_CLP_RATE = 950 # 1 USD = 950 CLP
CURRENCY_CODE = 'USD'
PAYPAL_MODE = 'sandbox'
PAYPAL_CLIENT_ID = 'AWxt2opz8NpD7WVy07cEdTbNEHn2hYV9AKP4-jdI0EHb4c9-j8cu1WpiVTWcNns23IpyDqzc4aiIrgsF'
PAYPAL_CLIENT_SECRET = 'EDATAkFgYRizcDwPHrtMDZS68KF59pAoVMawiRaVuN8s2bG3dM-Hl1CB3_h7iq8hAwAePiIJyfgFqljj'

# Configuración necesaria para el SDK de Python
paypalrestsdk.configure({
    "mode": settings.PAYPAL_MODE,
    "client_id": settings.PAYPAL_CLIENT_ID,
    "client_secret": settings.PAYPAL_CLIENT_SECRET,
})
# Debug para verificar
print("=== SETTINGS PAYPAL DEBUG ===")
print(f"PAYPAL_MODE: {PAYPAL_MODE}")
print(f"PAYPAL_CLIENT_ID: {PAYPAL_CLIENT_ID[:5]}...{PAYPAL_CLIENT_ID[-4:]}")
print("==============================")