from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.db.utils import IntegrityError
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from .models import Producto, UserProfile, Comentario, Marca, Categoria, CodigoDescuento, Proveedor

class CustomUserCreationForm(UserCreationForm):
    """
    Formulario de registro limpio para Stepback.
    Crea un User Y un UserProfile.
    """
    # Campos extra para el User
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=150, label="Nombre")
    last_name = forms.CharField(max_length=150, label="Apellido")
    
    # Campos extra para el UserProfile
    rut = forms.CharField(max_length=12)
    direccion = forms.CharField(max_length=255)
    telefono = forms.CharField(max_length=20)

    class Meta(UserCreationForm.Meta):
        model = User
        # Campos que se validarán en el modelo User
        fields = ("username", "email", "first_name", "last_name")

    def save(self, commit=True):
            # 1. Guarda el User (username, email, first_name, last_name, password)
            user = super().save(commit=False)
            user.first_name = self.cleaned_data.get('first_name')
            user.last_name = self.cleaned_data.get('last_name')
            user.email = self.cleaned_data.get('email')
            
            if commit:
                try:
                    user.save() # Guarda el User
                except IntegrityError:
                    # Si Django falla al guardar (ej: username duplicado, que es UNIQUE)
                    raise ValidationError(
                        "Este nombre de usuario ya está registrado. Por favor, elige otro.",
                        code='duplicate_username'
                    )

                # 2. Crea el UserProfile (con los datos extra)
                UserProfile.objects.create(
                    user=user,
                    rut=self.cleaned_data.get('rut'),
                    direccion=self.cleaned_data.get('direccion'),
                    telefono=self.cleaned_data.get('telefono')
                )
            return user
    

class ProductForm(forms.ModelForm):
    """
    Formulario para Crear y Actualizar Productos.
    """
    class Meta:
        model = Producto
        # Seleccionamos los campos que queremos en el formulario
        fields = [
            'nombre',
            'descripcion',
            'precio',
            'stock',
            'genero',
            'marca',
            'categoria',
            'proveedor',
            'imagen',
            'is_active'
        ]
        
        # Opcional: widgets para que se vea mejor con Bootstrap
        widgets = {
            'descripcion': forms.Textarea(attrs={'rows': 4}),
            'genero': forms.Select(attrs={'class': 'form-control'}),
            'proveedor': forms.Select(attrs={'class': 'form-control'}),
            'marca': forms.Select(attrs={'class': 'form-control'}),
            'categoria': forms.Select(attrs={'class': 'form-control'}),
        }



class ComentarioForm(forms.ModelForm):
    """
    Formulario para que un usuario deje un comentario y puntuación.
    """
    class Meta:
        model = Comentario
        # Seleccionamos los campos que el usuario debe llenar
        fields = [
            'rating',  # La puntuación (1-5)
            'texto'    # El texto del comentario
        ]
        
        widgets = {
            'texto': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Escribe tu opinión aquí...'}),
            'rating': forms.Select(attrs={'class': 'form-control'}),
        }
        
        labels = {
            'rating': 'Tu Puntuación (Estrellas)',
            'texto': 'Tu Comentario',
        }

class MarcaForm(forms.ModelForm):
    """
    Formulario para Crear y Actualizar Marcas.
    Incluye el campo de la imagen del logo.
    """
    class Meta:
        model = Marca
        # Incluimos 'nombre' y 'logo'
        fields = [
            'nombre',
            'logo' 
        ]
        
        widgets = {
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej: Nike, Adidas, Vans'}),
        }

# Asegúrate de que Categoria esté importado de .models al inicio
from .models import Categoria # <-- Debe estar aquí

class CategoriaForm(forms.ModelForm):
    """
    Formulario para Crear y Actualizar Categorías.
    """
    class Meta:
        model = Categoria
        # Solo necesitamos el nombre
        fields = ['nombre']
        
        widgets = {
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej: Running, Streetwear, Casual'}),
        }


from .models import CodigoDescuento 

class CodigoDescuentoForm(forms.ModelForm):
    """
    Formulario para Crear y Actualizar Códigos de Descuento.
    """
    class Meta:
        model = CodigoDescuento
        # Incluimos todos los campos del modelo
        fields = ['codigo', 'porcentaje_descuento', 'es_activo', 'fecha_expiracion']
        
        widgets = {
            'codigo': forms.TextInput(attrs={'placeholder': 'Ej: CYBER2025'}),
            'porcentaje_descuento': forms.NumberInput(attrs={'placeholder': 'Ej: 15 (para 15%)', 'min': 1, 'max': 99}),
            'fecha_expiracion': forms.DateInput(attrs={'type': 'date'}),
        }

class ProveedorForm(forms.ModelForm):
    """
    Formulario para Crear y Actualizar Proveedores.
    """
    class Meta:
        model = Proveedor
        # Incluimos todos los campos
        fields = ['nombre', 'api_url']
        
        widgets = {
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej: API Calzado Mayorista'}),
            'api_url': forms.URLInput(attrs={'placeholder': 'Ej: https://api.ejemplo.com/productos'}),
        }

class UserProfileEditForm(forms.ModelForm):
    # Campos del modelo User (nombre, apellido, email)
    first_name = forms.CharField(max_length=150, required=False, label="Nombre")
    last_name = forms.CharField(max_length=150, required=False, label="Apellido")
    email = forms.EmailField(required=True, label="Email")
    
    class Meta:
        model = UserProfile
        # Solo usamos los campos del UserProfile
        fields = ['rut', 'direccion', 'telefono']
        
        labels = {
            'rut': 'RUT/Identificación',
            'direccion': 'Dirección de Envío',
            'telefono': 'Teléfono de Contacto',
        }
    
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        # Inicializa los campos de User con los datos actuales
        if user:
            self.fields['first_name'].initial = user.first_name
            self.fields['last_name'].initial = user.last_name
            self.fields['email'].initial = user.email
            
        # Añadir estilos Bootstrap
        for field_name, field in self.fields.items():
            field.widget.attrs.update({'class': 'form-control'})

    def clean_email(self):
        email = self.cleaned_data['email']
        # Validación de unicidad de email (excluyendo al usuario actual)
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.user.pk).exists():
            raise forms.ValidationError("Este email ya está registrado por otra cuenta.")
        return email

    def save(self, commit=True):
        profile = super().save(commit=commit)
        user = profile.user
        
        # 2. Actualiza los campos del modelo User
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        user.email = self.cleaned_data['email']
        
        if commit:
            try:
                user.save()
            except IntegrityError:
                 raise ValidationError("Error al guardar el usuario. Datos duplicados.")
            
        return profile