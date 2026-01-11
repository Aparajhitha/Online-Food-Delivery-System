from django.db import models
from django.contrib.auth.models import User
from django import forms
import uuid
from django.contrib.auth.hashers import make_password, check_password
from decimal import Decimal
import random
from django.utils import timezone

class UserCreationForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('username', 'email', 'password')

class Cuisine(models.Model):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name

class Restaurant(models.Model):
    name = models.CharField(max_length=200)
    rating = models.FloatField()
    operating_hours = models.CharField(max_length=100)
    cuisine = models.ForeignKey(Cuisine, on_delete=models.CASCADE, related_name='restaurants')
    image = models.ImageField(upload_to='restaurants/', null=True, blank=True)
    address = models.TextField()
    restaurant_id = models.CharField(max_length=50, unique=True)
    password = models.CharField(max_length=128)
    latitude = models.FloatField(default=0.0)  # Add for map display
    longitude = models.FloatField(default=0.0)  # Add for map display

    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    def __str__(self):
        return self.name


class MenuItem(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='menu_items')
    name = models.CharField(max_length=200)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    available = models.BooleanField(default=True)
    image = models.ImageField(upload_to='menu_items/', null=True, blank=True)

    def __str__(self):
        return self.name

class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='cart')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Cart of {self.user.username}"

class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    menu_item = models.ForeignKey('MenuItem', on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.quantity} x {self.menu_item.name} (₹{self.quantity * self.menu_item.price})"
    
from django.db.models import Sum

class Order(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE,null=True)  # Added
    delivery_agent = models.ForeignKey('DeliveryAgent', on_delete=models.SET_NULL, null=True, blank=True)  # Added
    order_id = models.CharField(max_length=36, unique=True, blank=True, editable=False)
    address = models.TextField()
    contact_number = models.CharField(max_length=50)
    delivery_instructions = models.TextField(blank=True)
    payment_method = models.CharField(max_length=50)
    donation_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    estimated_delivery_time = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.pk and not self.order_id:
            self.order_id = str(uuid.uuid4())
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Order {self.id} by {self.user.username}"

    def calculate_subtotal(self):
        return sum(item.price * item.quantity for item in self.order_items.all())

    def calculate_gst(self):
        return self.calculate_subtotal() * Decimal('0.1')

    def calculate_total(self):
        subtotal = self.calculate_subtotal()
        gst = self.calculate_gst()
        platform_fee = Decimal('5.00')
        total = subtotal + gst + platform_fee + self.donation_amount
        return total

    @property
    def total_price(self):
        return self.calculate_total()

    def assign_delivery_agent(self):
        available_agents = DeliveryAgent.objects.filter(is_available=True)
        if available_agents:
            agent = random.choice(available_agents)
            self.delivery_agent = agent
            agent.is_available = False
            agent.save()
            self.save()

    def simulate_gps_update(self):
        if self.delivery_agent:
            self.delivery_agent.latitude += random.uniform(-0.001, 0.001)
            self.delivery_agent.longitude += random.uniform(-0.001, 0.001)
            self.delivery_agent.save()

class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name='order_items', on_delete=models.CASCADE)
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.quantity} x {self.menu_item.name} in Order {self.order.id}"
    
class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    address = models.CharField(max_length=255, blank=True)
    contact_number = models.CharField(max_length=15, blank=True)
    latitude = models.FloatField(default=0.0)  # Add for map display
    longitude = models.FloatField(default=0.0)  # Add for map display

    def __str__(self):
        return f"Profile for {self.user.username}"

# restaurant/models.py
class WebsiteRating(models.Model):
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    rating = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)


class DeliveryAgent(models.Model):
    name = models.CharField(max_length=100)
    is_available = models.BooleanField(default=True)
    latitude = models.FloatField(default=0.0)
    longitude = models.FloatField(default=0.0)

    def __str__(self):
        return self.name

class Invoice(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='invoice')
    invoice_number = models.CharField(max_length=36, unique=True, default=uuid.uuid4)
    created_at = models.DateTimeField(auto_now_add=True)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    gst = models.DecimalField(max_digits=10, decimal_places=2)
    platform_fee = models.DecimalField(max_digits=10, decimal_places=2, default=5.00)
    donation_amount = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"Invoice {self.invoice_number} for Order {self.order.id}"
    
class Ticket(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    order = models.ForeignKey('Order', null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Ticket from {self.name} - {self.subject}"
    

