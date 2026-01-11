from django.urls import path
from . import views

app_name = 'restaurant_admin'

urlpatterns = [
    path('', views.homepage, name='homepage'),
    path('login/', views.admin_login, name='admin_login'),
    path('admin-home/', views.admin_home, name='admin_home'),
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('add/', views.add_item, name='add_item'),
    path('remove/', views.remove_item, name='remove_item'),
    path('update/', views.update_item, name='update_item'),
    path('logout/', views.logout, name='logout'),
]