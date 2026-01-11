from django.urls import path
from . import views

urlpatterns = [
    path('select_payment/', views.select_payment, name='select_payment'),
    path('create_checkout_session/', views.create_checkout_session, name='create_checkout_session'),
    path('payment_success/', views.payment_success, name='payment_success'),
    path('payment_cancel/', views.payment_cancel, name='payment_cancel'),
    path('cash_on_delivery/', views.cash_on_delivery, name='cash_on_delivery'),
    path('payment/<str:order_id>/', views.payment_view, name='payment'),
    path('initiate_payment/<uuid:order_id>/', views.initiate_payment, name='initiate_payment'),
    path('card_payment/<uuid:order_id>/', views.card_payment, name='card_payment'),
]