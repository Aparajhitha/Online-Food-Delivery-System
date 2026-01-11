import requests
from django.core.mail import EmailMessage
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from decouple import config

MAPMYINDIA_API_KEY = config('MAPMYINDIA_API_KEY')  # Loaded from .env

def calculate_eta(order):
    if order.delivery_agent and order.user.userprofile:
        # Use MapmyIndia Directions API to calculate driving duration
        origin = f"{order.restaurant.latitude},{order.restaurant.longitude}"
        destination = f"{order.user.userprofile.latitude},{order.user.userprofile.longitude}"
        mapmyindia_url = f"https://apis.mapmyindia.com/advancedmaps/v1/{MAPMYINDIA_API_KEY}/route?start={origin}&destination={destination}&route_type=driving"
        
        try:
            response = requests.get(mapmyindia_url)
            response.raise_for_status()
            data = response.json()
            if 'results' in data and 'trips' in data['results'] and data['results']['trips']:
                duration = data['results']['trips'][0]['duration']  # Duration in seconds
                return duration / 60  # Convert to minutes
            else:
                print(f"MapmyIndia Directions API response error: {data}")
        except (requests.RequestException, KeyError) as e:
            print(f"MapmyIndia Directions API error: {e}")
    
    return 15  # Fallback ETA in minutes

def geocode_address(address):
    # Use MapmyIndia Geocoding API to geocode the address
    mapmyindia_url = f"https://apis.mapmyindia.com/advancedmaps/v1/{MAPMYINDIA_API_KEY}/geocode?address={address}"
    
    try:
        response = requests.get(mapmyindia_url)
        response.raise_for_status()
        data = response.json()
        if 'results' in data and data['results']:
            location = data['results'][0]['geometry']['location']
            return float(location['lat']), float(location['lng'])
        else:
            print(f"MapmyIndia Geocoding API response error: {data}")
    except (requests.RequestException, KeyError) as e:
        print(f"MapmyIndia Geocoding API error: {e}")
    
    return 0, 0  # Fallback coordinates

def send_notification(user_id, message):
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f'user_{user_id}',
        {
            'type': 'notify',
            'message': message
        }
    )

def generate_invoice_pdf(invoice):
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    p.drawString(100, 750, f"Invoice for Order #{invoice.order.order_id}")
    p.drawString(100, 730, f"Date: {invoice.created_at.strftime('%Y-%m-%d')}")
    p.drawString(100, 710, f"Customer: {invoice.order.user.username}")
    p.drawString(100, 690, f"Restaurant: {invoice.order.restaurant.name}")
    p.drawString(100, 670, "Items:")
    y = 650
    for item in invoice.order.order_items.all():
        p.drawString(120, y, f"{item.menu_item.name} x{item.quantity} - ₹{item.price}")
        y -= 20
    p.drawString(100, y - 20, f"Subtotal: ₹{invoice.subtotal}")
    p.drawString(100, y - 40, f"GST: ₹{invoice.gst}")
    p.drawString(100, y - 60, f"Platform Fee: ₹{invoice.platform_fee}")
    p.drawString(100, y - 80, f"Donation: ₹{invoice.donation_amount}")
    p.drawString(100, y - 100, f"Total: ₹{invoice.total}")
    p.showPage()
    p.save()
    buffer.seek(0)
    return buffer

def send_invoice_email(invoice):
    pdf = generate_invoice_pdf(invoice)
    email = EmailMessage(
        subject=f'Invoice for Order #{invoice.order.order_id} - Foodzz',
        body=f'Dear {invoice.order.user.username},\n\nThank you for your order! Please find your invoice attached.\n\nBest regards,\nFoodzz Team',
        from_email='myfoodzzapp@gmail.com',
        to=[invoice.order.user.email],
    )
    email.attach(f'invoice_{invoice.order.order_id}.pdf', pdf.getvalue(), 'application/pdf')
    email.send()