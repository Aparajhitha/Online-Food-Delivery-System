from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User  # Import the default User model
from django import forms
from restaurant.models import MenuItem
from django.core.validators import validate_email
from django.core.exceptions import ValidationError

class LoginForm(AuthenticationForm):
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Username'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Password'})
    )

class UserRegisterForm(UserCreationForm):  # Inherit from UserCreationForm
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']

class OrderForm(forms.Form):
    menu_item = forms.ModelChoiceField(queryset=None)
    quantity = forms.IntegerField(min_value=1)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['menu_item'].queryset = MenuItem.objects.filter(available=True)

from .models import Ticket, Order

class TicketForm(forms.ModelForm):
    order_id = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = Ticket
        fields = ['name', 'email', 'subject', 'message', 'order_id']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Your name'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Your email'}),
            'subject': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Subject'}),
            'message': forms.Textarea(attrs={'class': 'form-control', 'placeholder': 'Your message'}),
        }

    def clean_email(self):
        email = self.cleaned_data['email']
        validate_email(email)
        return email

    def save(self, commit=True):
        instance = super().save(commit=False)
        order_id = self.cleaned_data.get('order_id')
        if order_id:
            instance.order = Order.objects.filter(order_id=order_id).first()
        if commit:
            instance.save()
        return instance