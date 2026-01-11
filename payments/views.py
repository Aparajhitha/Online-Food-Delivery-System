import stripe
from django.conf import settings
from django.shortcuts import render, redirect
from django.http import JsonResponse
from restaurant.models import Order
from decimal import Decimal
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt

stripe.api_key = settings.STRIPE_SECRET_KEY

def select_payment(request):
    order_id = request.session.get('current_order_id')
    print(f"Session Order ID: {order_id}")  # Debug output
    if not order_id:
        return render(request, 'payments/error.html', {'error': 'No order found. Please start the checkout process again.'})
    
    try:
        order = Order.objects.get(order_id=order_id)
        print(f"Order: {order}, Total Price: {order.total_price}")  # Debug output
    except Order.DoesNotExist:
        return render(request, 'payments/error.html', {'error': 'Order not found.'})
    
    context = {
        'order': order,
    }
    return render(request, 'payments/select_payment.html', context)

@csrf_exempt
@require_POST
def create_checkout_session(request):
    data = JsonResponse.loads(request.body)
    payment_method_id = data.get('payment_method_id')
    order_id = data.get('order_id')

    try:
        order = Order.objects.get(order_id=order_id)
        session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[{
                'price_data': {
                    'currency': 'inr',
                    'product_data': {
                        'name': f'Order {order.order_id}',
                    },
                    'unit_amount': int(order.total_price * 100),  # Amount in paise
                },
                'quantity': 1,
            }],
            mode='payment',
            success_url='your_success_url',
            cancel_url='your_cancel_url',
        )
        return JsonResponse({'sessionId': session.id})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

def payment_success(request):
    order_id = request.GET.get('order_id')
    if not order_id:
        return render(request, 'payments/error.html', {'error': 'Invalid payment session.'})

    try:
        order = Order.objects.get(order_id=order_id)
        order.status = 'processing'
        order.payment_method = 'Card'  # Update to Card for card payments
        order.save()

        if 'current_order_id' in request.session:
            del request.session['current_order_id']

        order_items = order.order_items.all()
        return render(request, 'restaurant/order_confirmation.html', {'order': order, 'order_items': order_items})

    except Order.DoesNotExist:
        return render(request, 'payments/error.html', {'error': 'Order not found.'})

def payment_cancel(request):
    order_id = request.session.get('current_order_id', 'Unknown')
    return render(request, 'payments/payment_cancel.html', {'order_id': order_id})

def cash_on_delivery(request):
    order_id = request.session.get('current_order_id')
    if not order_id:
        return render(request, 'payments/error.html', {'error': 'No order found.'})
    
    try:
        order = Order.objects.get(order_id=order_id)
        order.status = 'processing'
        order.payment_method = 'Cash on Delivery'
        order.save()
        
        # Clear the session
        if 'current_order_id' in request.session:
            del request.session['current_order_id']
        
        # Generate ticket context
        ticket_context = {
            'order_id': order.order_id,
            'order_total': order.calculate_total(),
            'order_date': order.created_at,
            'delivery_address': order.address,
            'payment_method': order.payment_method,
        }
        return render(request, 'payments/ticket.html', ticket_context)
    
    except Order.DoesNotExist:
        return render(request, 'payments/error.html', {'error': 'Order not found.'})
    
def payment_view(request, order_id):
    order = get_object_or_404(Order, order_id=order_id)
    items = order.order_items.all()
    print(f"Order ID: {order.order_id}")
    print(f"Items: {[(item.menu_item.name, item.price, item.quantity) for item in items]}")
    print(f"Donation Amount: {order.donation_amount}")
    print(f"Total Price: {order.total_price}")
    return render(request, 'select_payment.html', {'order': order})

from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.csrf import csrf_exempt
from urllib.parse import urlencode
from django.urls import reverse
import qrcode
from io import BytesIO
import base64
from PIL import Image

@csrf_exempt
def initiate_payment(request, order_id):
    order = get_object_or_404(Order, order_id=order_id)
    total = order.total_price

    print(f"Initiate Payment - Order ID: {order.order_id}, Total: {total}")

    if total <= Decimal('5.00'):
        return render(request, 'error.html', {'message': 'Invalid total amount. Please ensure your order has items.'})

    # Generate UPI link
    upi_params = {
        'pa': 'your-upi-id@upi',
        'pn': 'Foodzz',
        'am': total,
        'cu': 'INR',
        'tr': order.order_id,
    }
    upi_link = f"upi://pay?{urlencode(upi_params)}"

    # Generate QR code for the UPI link
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(upi_link)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Convert the QR code image to a base64 string to embed in the template
    buffered = BytesIO()
    img.save(buffered, format="PNG")
    qr_code_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
    qr_code_data_url = f"data:image/png;base64,{qr_code_base64}"

    context = {
        'order': order,
        'upi_link': upi_link,
        'qr_code_data_url': qr_code_data_url,
    }
    return render(request, 'payments/upi_payment.html', context)

def card_payment(request, order_id):
    order = get_object_or_404(Order, order_id=order_id)
    return render(request, 'payments/card_payment.html', {'order': order, 'stripe_publishable_key': settings.STRIPE_PUBLISHABLE_KEY})