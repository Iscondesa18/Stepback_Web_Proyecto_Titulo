from django.conf import settings # <-- ¡CORRECCIÓN! Importamos la configuración global

def paypal_settings(request):
    """
    Context processor para hacer disponible la configuración de PayPal en templates
    """
    return {
        # Usamos settings.PAYPAL_CLIENT_ID directamente. Si no existe, devolvemos ''
        'PAYPAL_CLIENT_ID': getattr(settings, 'PAYPAL_CLIENT_ID', ''),
        
        # Usamos settings.PAYPAL_MODE. Si no existe, devolvemos 'sandbox'
        'PAYPAL_MODE': getattr(settings, 'PAYPAL_MODE', 'sandbox'),
    }