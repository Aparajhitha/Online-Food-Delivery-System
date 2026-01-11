from django.contrib import admin
from .models import Restaurant, Cuisine, MenuItem  # Import your models
from django.contrib.auth.admin import UserAdmin
# Register the other models
admin.site.register(Restaurant)
admin.site.register(Cuisine)
admin.site.register(MenuItem)
