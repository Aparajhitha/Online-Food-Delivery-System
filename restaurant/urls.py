from django.urls import path
from . import views
from . import consumers

websocket_urlpatterns = [
    path('ws/order/<str:order_id>/', consumers.OrderTrackingConsumer.as_asgi()),
    path('ws/user/<str:user_id>/', consumers.UserNotificationConsumer.as_asgi()),
]

urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.login_view, name='login_view'),
    path('logout/', views.logout_view, name='logout_view'),
    path('register/', views.register, name='register'),
    path('restaurants/', views.restaurant_list_view, name='restaurant_list_view'),
    path('restaurant/<int:restaurant_id>/', views.restaurant_detail, name='restaurant_detail'),
    path('menu/<int:restaurant_id>/', views.restaurant_menu_view, name='restaurant_menu_view'),
    path('menu-detail/<int:restaurant_id>/', views.menu_detail_view, name='menu_detail_view'),
    path('cart/', views.cart_view, name='cart_view'),
    path('cart/add/', views.add_to_cart, name='add_to_cart'),
    path('cart/remove/<int:item_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('cart/update/', views.update_cart, name='update_cart'),
    path('checkout/', views.checkout, name='checkout'),
    path('order/history/', views.order_furnished_history, name='order_history'),
    path('order/<str:order_id>/', views.order_detail, name='order_detail'),
    path('order_confirmation/<str:order_id>/', views.order_confirmation, name='order_confirmation'),
    path('place-order/', views.place_order, name='place_order'),
    path('payment_methods/', views.payment_methods_view, name='payment_methods'),
    path('search/', views.search_restaurants, name='search_restaurants'),
    path('about/', views.about_view, name='about_view'),
    path('contact/', views.contact_view, name='contact'),
    path('profile/', views.profile, name='profile'),
    path('toggle-veg-mode/', views.toggle_veg_mode, name='toggle_veg_mode'),
    path('rate-website/', views.rate_website, name='rate_website'),
    path('order/<str:order_id>/confirm/', views.confirm_order, name='confirm_order'),
    path('order/<str:order_id>/prepare/', views.start_preparation, name='start_preparation'),
    path('order/<str:order_id>/out-for-delivery/', views.out_for_delivery, name='out_for_delivery'),
    path('order/<str:order_id>/delivered/', views.mark_delivered, name='mark_delivered'),
    path('order/<str:order_id>/summary/', views.order_summary, name='order_summary'),
    path('support/', views.support, name='support'),
    path('track_order/<str:order_id>/', views.track_order, name='track_order'),
    path('support/<str:order_id>/', views.support_home, name='support_home'),
    path('support/', views.support_home, name='support_home'),  # Fallback for no order_id
    path('ticket/', views.ticket, name='ticket'),
    path('ticket-success/', views.ticket_success, name='ticket_success'),
    path('payment-summary/<str:order_id>/', views.order_summary, name='payment_summary'),
]