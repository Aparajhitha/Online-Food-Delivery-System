from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.http import JsonResponse, HttpResponse
from django.db.models import Q
from decimal import Decimal
import json
from django.contrib.auth import authenticate, login
import logging
import uuid
from .models import Restaurant, Order, Cart, CartItem, Cuisine, OrderItem, UserProfile, WebsiteRating, MenuItem
from .forms import UserRegisterForm
from django.db.models import Sum
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt
from django.db import IntegrityError
from django.core.paginator import Paginator
import random
from django.conf import settings
from .models import Order, Restaurant, OrderItem, Invoice, DeliveryAgent
from .utils import generate_invoice_pdf, send_invoice_email
from datetime import datetime, timedelta
from .utils import calculate_eta
from django.utils import timezone
from .models import Order, Restaurant, OrderItem, Invoice, DeliveryAgent, MenuItem, UserProfile
from .utils import generate_invoice_pdf, send_invoice_email, geocode_address, send_notification, calculate_eta
from datetime import datetime, timedelta
import json
from decimal import Decimal
import threading
import time
from .models import Order, Invoice, Ticket
from .forms import TicketForm
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.core.exceptions import ValidationError

# Set up logging
logger = logging.getLogger(__name__)

def home(request):
    cart_count = 0
    profile = None
    if request.user.is_authenticated:
        try:
            cart_count = request.user.cart.items.aggregate(total=Sum('quantity'))['total'] or 0
            profile, created = UserProfile.objects.get_or_create(
                user=request.user,
                defaults={'address': '', 'contact_number': ''}
            )
        except Cart.DoesNotExist:
            logger.info(f"No cart found for user {request.user.username}")
    return render(request, 'restaurant/home.html', {
        'cart_count': cart_count,
        'profile': profile
    })

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                logger.info(f"User {user.username} logged in")
                UserProfile.objects.get_or_create(
                    user=user,
                    defaults={'address': '', 'contact_number': ''}
                )
                return redirect('home')
            else:
                logger.warning(f"Failed login attempt for username: {username}")
                form.add_error(None, "Invalid credentials")
        else:
            logger.warning("Invalid form submission for login")
    else:
        form = AuthenticationForm()
    return render(request, 'restaurant/login.html', {'form': form})

def logout_view(request):
    logout(request)
    return redirect('home')

def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        email = request.POST.get('email')  # get email manually
        if form.is_valid():
            user = form.save(commit=False)
            user.email = email  # assign email BEFORE saving
            user.save()
            UserProfile.objects.create(user=user, address="", contact_number="")
            login(request, user)
            messages.success(request, "Registration successful!")
            return redirect('home')
        else:
            logger.warning("Invalid form submission for registration")
    else:
        form = UserCreationForm()
    return render(request, 'restaurant/register.html', {'form': form})

# restaurant/views.py
def rate_website(request):
    if request.method == "POST":
        rating = int(request.POST.get('rating'))
        WebsiteRating.objects.update_or_create(user=request.user, defaults={'rating': rating})
    return redirect('profile')

def profile(request):
    user_rating = WebsiteRating.objects.filter(user=request.user).first()
    user_rating = user_rating.rating if user_rating else 0
    return render(request, 'restaurant/profile.html', {'user_rating': user_rating})


@login_required
def order_furnished_history(request):
    orders_details = Order.objects.filter(user=request.user).order_by('-created_at').prefetch_related('order_items')
    paginator = Paginator(orders_details, 10)  # Show 10 orders per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(request, 'restaurant/order_history.html', {'orders_details': page_obj})

@login_required
def payment_methods_view(request):
    if request.method == 'POST':
        selected_payment_method = request.POST.get('payment_method')
        request.session['selected_payment_method'] = selected_payment_method
        request.session.modified = True
        return redirect('checkout')
    payment_methods = ['UPI', 'Credit/Debit Card', 'Net Banking', 'Sodexo', 'Cash on Delivery']
    return render(request, 'restaurant/payment_methods.html', {'payment_methods': payment_methods})

# Add other views (e.g., cart_view) if needed

@login_required
def add_to_cart(request):
    if request.method != 'POST':
        logger.error('Invalid request method: %s', request.method)
        return JsonResponse({'success': False, 'error': 'Invalid request method'}, status=400)

    try:
        data = json.loads(request.body)
        menu_item_id = data.get('menu_item_id')
        quantity = data.get('quantity', 1)

        # Log request details
        logger.debug('add_to_cart request: user=%s, menu_item_id=%s, quantity=%s', 
                     request.user.username, menu_item_id, quantity)

        # Validate inputs
        if not menu_item_id:
            logger.error('Missing menu_item_id in request')
            return JsonResponse({'success': False, 'error': 'Menu item ID is required'}, status=400)
        
        try:
            menu_item_id = int(menu_item_id)
            quantity = int(quantity)
        except (ValueError, TypeError):
            logger.error('Invalid menu_item_id or quantity: %s, %s', menu_item_id, quantity)
            return JsonResponse({'success': False, 'error': 'Invalid menu item ID or quantity'}, status=400)

        if quantity < 1:
            logger.error('Invalid quantity: %s', quantity)
            return JsonResponse({'success': False, 'error': 'Quantity must be at least 1'}, status=400)

        # Fetch menu item
        try:
            menu_item = MenuItem.objects.get(id=menu_item_id)
            logger.debug('Menu item found: %s', menu_item.name)
        except MenuItem.DoesNotExist:
            logger.error('Menu item not found: %s', menu_item_id)
            return JsonResponse({'success': False, 'error': f'Menu item with ID {menu_item_id} not found'}, status=400)

        # Create or update cart
        try:
            # Check if cart exists, create if not
            try:
                cart = Cart.objects.get(user=request.user)
                logger.debug('Existing cart found for user: %s', request.user.username)
            except Cart.DoesNotExist:
                cart = Cart.objects.create(user=request.user)
                logger.debug('New cart created for user: %s', request.user.username)

            # Create or update cart item
            cart_item, created = CartItem.objects.get_or_create(
                cart=cart,
                menu_item=menu_item,
                defaults={'quantity': quantity}
            )
            if not created:
                cart_item.quantity += quantity
                cart_item.save()
                logger.debug('Updated cart item: %s, new quantity=%s', menu_item.name, cart_item.quantity)
            else:
                logger.debug('Created cart item: %s, quantity=%s', menu_item.name, quantity)

            cart_count = sum(item.quantity for item in cart.items.all())
            logger.info('Item added to cart: menu_item_id=%s, quantity=%s, user=%s, cart_count=%s', 
                        menu_item_id, quantity, request.user.username, cart_count)
            return JsonResponse({
                'success': True,
                'cart_count': cart_count,
                'message': 'Item added to cart!'
            })
        except IntegrityError as e:
            logger.exception('Database integrity error for user=%s, menu_item_id=%s: %s', 
                            request.user.username, menu_item_id, str(e))
            return JsonResponse({'success': False, 'error': 'Failed to update cart due to database error'}, status=500)
        except Exception as e:
            logger.exception('Error updating cart for user=%s, menu_item_id=%s: %s', 
                            request.user.username, menu_item_id, str(e))
            return JsonResponse({'success': False, 'error': f'Failed to update cart: {str(e)}'}, status=500)

    except json.JSONDecodeError:
        logger.error('Invalid JSON in request body')
        return JsonResponse({'success': False, 'error': 'Invalid JSON data'}, status=400)
    except Exception as e:
        logger.exception('Unexpected error in add_to_cart for user=%s: %s', request.user.username, str(e))
        return JsonResponse({'success': False, 'error': f'Internal server error: {str(e)}'}, status=500)

def restaurant_list_view(request):
    # Define vegetarian cuisines
    VEGETARIAN_CUISINES = [
        "Indian Vegetarian",
        "South Indian",
        "Jain",
        "Vegetarian",
        # Add more vegetarian cuisines as needed
    ]

    # Start with all restaurants
    restaurants = Restaurant.objects.all()

    # Get filter parameters
    cuisine = request.GET.get('cuisine')
    rating = request.GET.get('rating')

    # Apply Veg Mode filter if enabled
    if request.session.get('veg_mode', False):
        restaurants = restaurants.filter(cuisine__name__in=VEGETARIAN_CUISINES)

    # Apply cuisine filter
    if cuisine:
        if request.session.get('veg_mode', False):
            if cuisine in VEGETARIAN_CUISINES:
                restaurants = restaurants.filter(cuisine__name__icontains=cuisine)
        else:
            restaurants = restaurants.filter(cuisine__name__icontains=cuisine)

    # Apply rating filter
    if rating:
        try:
            restaurants = restaurants.filter(rating__gte=float(rating))
        except ValueError:
            pass  # Ignore invalid rating input

    # Get all cuisines for the filter dropdown
    cuisines = Cuisine.objects.all()

    # Calculate cart count for authenticated users
    cart_count = 0
    if request.user.is_authenticated:
        try:
            cart = request.user.cart
            cart_count = cart.items.count()
        except Cart.DoesNotExist:
            cart = Cart.objects.create(user=request.user)

    return render(request, 'restaurant/restaurant_list.html', {
        'restaurants': restaurants,
        'cuisine': cuisine,
        'rating': rating,
        'cuisines': cuisines,
        'cart_count': cart_count,
        'veg_mode': request.session.get('veg_mode', False),
        'vegetarian_cuisines': VEGETARIAN_CUISINES  # Pass the list to the template
    })

# Add toggle_veg_mode view
def toggle_veg_mode(request):
    if request.method == "POST":
        request.session['veg_mode'] = 'veg_mode' in request.POST
        request.session.modified = True
        # Redirect to the previous page or a default page
        next_url = request.POST.get('next', request.META.get('HTTP_REFERER', 'restaurant_list'))
        return redirect(next_url)
    return redirect('restaurant_list')

@login_required
def restaurant_detail(request, restaurant_id):
    restaurant = get_object_or_404(Restaurant, id=restaurant_id)
    menu_items = restaurant.menuitem_set.filter(available=True)
    cart = request.user.cart if request.user.is_authenticated else None
    cart_items = cart.items.all() if cart else []
    cart_count = cart.items.count() if cart else 0
    context = {
        'restaurant': restaurant,
        'menu_items': menu_items,
        'cart_count': cart_count,
        'cart_items': cart_items
    }
    for item in menu_items:
        cart_item = cart_items.filter(menu_item=item).first()
        context[f'cart_item_{item.id}'] = cart_item
    return render(request, 'restaurant/menu_items.html', context)

@login_required
def restaurant_menu_view(request, restaurant_id):
    restaurant = get_object_or_404(Restaurant, id=restaurant_id)
    menu_items = MenuItem.objects.filter(restaurant=restaurant, available=True)
    cart_count = 0
    if request.user.is_authenticated:
        try:
            cart_count = request.user.cart.items.aggregate(total=Sum('quantity'))['total'] or 0
        except Cart.DoesNotExist:
            logger.info(f"No cart found for user {request.user.username}")
    return render(request, 'restaurant/menu_detail.html', {
        'restaurant': restaurant,
        'menu_items': menu_items,
        'cart_count': cart_count
    })

@login_required
def remove_from_cart(request, item_id):
    if request.method == 'POST':
        try:
            cart_item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
            cart_item.delete()
            cart_count = request.user.cart.items.aggregate(total=Sum('quantity'))['total'] or 0
            return JsonResponse({
                'success': True,
                'cart_count': cart_count,
                'message': 'Item removed from cart.'
            })
        except CartItem.DoesNotExist:
            logger.error(f"Cart item {item_id} not found")
            return JsonResponse({'success': False, 'error': 'Cart item not found'}, status=404)
        except Exception as e:
            logger.error(f"Unexpected error in remove_from_cart: {str(e)}")
            return JsonResponse({'success': False, 'error': f'Unable to remove item: {str(e)}'}, status=500)
    return JsonResponse({'success': False, 'error': 'Invalid request'}, status=400)
@login_required
def cart_view(request):
    try:
        cart = Cart.objects.get(user=request.user)
    except Cart.DoesNotExist:
        cart = Cart.objects.create(user=request.user)
    
    cart_items = CartItem.objects.filter(cart=cart)
    cart_items_data = []
    
    subtotal = Decimal('0.00')
    for cart_item in cart_items:
        item_total = cart_item.menu_item.price * cart_item.quantity
        cart_items_data.append({
            'id': cart_item.id,  # Ensure the CartItem ID is included for quantity updates
            'menu_item': cart_item.menu_item,
            'quantity': cart_item.quantity,
            'total': item_total,
        })
        subtotal += item_total
    
    # Calculate GST (10%) and platform fee
    gst = subtotal * Decimal('0.10')
    platform_fee = Decimal('5.00')
    total = subtotal + gst + platform_fee
    
    return render(request, 'restaurant/cart.html', {
        'cart_items': cart_items_data,
        'subtotal': subtotal,
        'gst': gst,
        'platform_fee': platform_fee,
        'total': total,
    })

@login_required
def update_cart(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            cart_item_id = data.get('cart_item_id')
            action = data.get('action')
            logger.debug(f"Update cart request: cart_item_id={cart_item_id}, action={action}, user={request.user.username}")
            cart_item = get_object_or_404(CartItem, id=cart_item_id, cart__user=request.user)
            logger.debug(f"Found cart item: id={cart_item.id}, menu_item_id={cart_item.menu_item_id}, quantity={cart_item.quantity}")
            if action == 'increase':
                cart_item.quantity += 1
                cart_item.save()
                logger.info(f"Increased quantity for cart item {cart_item.id} to {cart_item.quantity}")
            elif action == 'decrease':
                if cart_item.quantity > 1:
                    cart_item.quantity -= 1
                    cart_item.save()
                    logger.info(f"Decreased quantity for cart item {cart_item.id} to {cart_item.quantity}")
                else:
                    cart_item.delete()
                    logger.info(f"Deleted cart item {cart_item.id} due to quantity reaching 0")
            cart = cart_item.cart if cart_item.quantity > 0 else Cart.objects.get(user=request.user)
            cart_items = cart.items.all()
            subtotal = sum(item.menu_item.price * item.quantity for item in cart_items)
            gst = subtotal * Decimal('0.10')
            platform_fee = Decimal('5.00')
            total = subtotal + gst + platform_fee
            item_total = cart_item.menu_item.price * cart_item.quantity if cart_item.quantity > 0 else Decimal('0.00')
            return JsonResponse({
                'success': True,
                'subtotal': float(subtotal),
                'gst': float(gst),
                'platform_fee': float(platform_fee),
                'total': float(total),
                'item_total': float(item_total),
                'cart_count': sum(item.quantity for item in cart_items),
                'message': 'Cart updated.'
            })
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error: {str(e)}")
            return JsonResponse({'success': False, 'error': 'Invalid JSON'}, status=400)
        except CartItem.DoesNotExist:
            logger.error(f"Cart item {cart_item_id} not found for user {request.user.username}")
            return JsonResponse({'success': False, 'error': 'Cart item not found'}, status=404)
        except Exception as e:
            logger.error(f"Unexpected error in update_cart: {str(e)}")
            return JsonResponse({'success': False, 'error': f'Unable to update cart: {str(e)}'}, status=500)
    return JsonResponse({'success': False, 'error': 'Invalid request'}, status=400)

def search_restaurants(request):
    query = request.GET.get('q', '').strip()
    restaurants = []
    menu_items = []
    cart_count = request.user.cart.items.count() if request.user.is_authenticated else 0

    if query:
        restaurants = Restaurant.objects.filter(
            Q(name__icontains=query) |
            Q(cuisine__name__icontains=query)
        )
        menu_items = MenuItem.objects.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(restaurant__name__icontains=query)  # Include items from matching restaurants
        )

    context = {
        'query': query,
        'restaurants': restaurants,
        'menu_items': menu_items,
        'cart_count': cart_count
    }
    return render(request, 'restaurant/search_results.html', context)

def about_view(request):
    cart_count = request.user.cart.items.count() if request.user.is_authenticated else 0
    return render(request, 'restaurant/about.html', {'cart_count': cart_count})

def contact_view(request):
    cart_count = request.user.cart.items.count() if request.user.is_authenticated else 0
    return render(request, 'restaurant/contact.html', {'cart_count': cart_count})

@login_required
def order_detail(request, order_id):
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    cart_count = request.user.cart.items.aggregate(total=Sum('quantity'))['total'] or 0
    return render(request, 'restaurant/order_detail.html', {
        'order': order,
        'cart_count': cart_count
    })

def menu_detail_view(request, restaurant_id=None):
    return HttpResponse(f"Menu page, restaurant ID: {restaurant_id or 'not specified'}")

def menu_list(request):
    menu_items = MenuItem.objects.filter(available=True)  # Show only available items to customers
    return render(request, 'restaurant/menu.html', {'menu_items': menu_items})

def process_payment(payment_method, total_price):
    if payment_method == "Cash on Delivery":
        return True, "Payment will be collected on delivery."
    elif payment_method in ["Credit/Debit Card", "UPI"]:
        # Simulate payment gateway (replace with actual integration)
        # For testing, simulate a failure 50% of the time
        import random
        success = random.choice([True, False])  # Simulate success/failure
        if success:
            logger.info(f"Payment of ₹{total_price} via {payment_method} successful.")
            return True, f"Payment successful via {payment_method}."
        else:
            logger.info(f"Payment of ₹{total_price} via {payment_method} failed.")
            return False, "Payment failed due to insufficient funds or declined transaction."
    else:
        return False, "Invalid payment method."

@login_required
def checkout(request):
    cart_items = []
    subtotal = Decimal('0.00')
    
    cart, created = Cart.objects.get_or_create(user=request.user)
    cart_items = cart.items.all()
    subtotal = sum(item.menu_item.price * item.quantity for item in cart_items)
    
    if not cart_items:
        messages.error(request, "Your cart is empty.")
        return redirect('cart_view')
    
    gst = subtotal * Decimal('0.10')
    platform_fee = Decimal('5.00')
    donation_added = request.session.get('donation_added', False)
    donation_amount = Decimal('4.00') if donation_added else Decimal('0.00')
    total_price = subtotal + gst + platform_fee + donation_amount

    user_profile, created = UserProfile.objects.get_or_create(
        user=request.user,
        defaults={'address': '', 'contact_number': ''}
    )

    delivery_address = user_profile.address or "No. 8, 9th Avenue, Sivasakthi Nagar, A sector"
    contact_number = user_profile.contact_number or "Vani Gopi, +91-9884775849"
    selected_payment_method = request.session.get('selected_payment_method', "Cash on Delivery")

    if request.method == 'POST':
        logger.info(f"Checkout POST request received for user {request.user.username}")
        logger.debug(f"Form data: {request.POST}")
        
        selected_payment_method = request.POST.get('selected_payment_method', selected_payment_method)
        request.session['selected_payment_method'] = selected_payment_method
        logger.info(f"Selected payment method: {selected_payment_method}")

        donation_added = request.POST.get('donation_added', 'false').lower() == 'true'
        donation_amount = Decimal('4.00') if donation_added else Decimal('0.00')
        total_price = subtotal + gst + platform_fee + donation_amount
        request.session['donation_added'] = donation_added

        order_data = {
            'user': request.user,
            'address': request.POST.get('address', delivery_address) or "Default Address",
            'contact_number': request.POST.get('contact_number', contact_number) or "Default Contact",
            'delivery_instructions': request.POST.get('delivery_instructions', ''),
            'payment_method': selected_payment_method,
            'donation_amount': donation_amount,
            'status': 'pending',
        }

        try:
            logger.info("Attempting to create order...")
            order = Order.objects.create(**order_data)
            logger.info(f"Order created: ID {order.id}, Order ID {order.order_id} for user {request.user.username}")
            
            for cart_item in cart_items:
                OrderItem.objects.create(
                    order=order,
                    menu_item=cart_item.menu_item,
                    quantity=cart_item.quantity,
                    price=cart_item.menu_item.price
                )
                logger.info(f"Created OrderItem for Order {order.order_id}: {cart_item.menu_item.name}, Quantity: {cart_item.quantity}")

            cart.items.all().delete()
            logger.info(f"Cart cleared for user {request.user.username}")

            request.session['current_order_id'] = order.order_id

            if selected_payment_method == "Cash on Delivery":
                order.status = 'processing'
                order.save()
                messages.success(request, f"Order placed successfully! Your Order ID is {order.order_id}.")
                logger.info("Redirecting to order_confirmation for COD payment")
                return redirect('order_confirmation', order_id=order.order_id)
            else:  # UPI or other payment methods
                logger.info(f"Redirecting to select_payment for payment method: {selected_payment_method}")
                return redirect('select_payment')

        except Exception as e:
            logger.error(f"Error creating order for user {request.user.username}: {str(e)}")
            messages.error(request, f"Error placing order: {str(e)}. Please try again.")
            return redirect('checkout')

    context = {
        'cart_items': cart_items,
        'subtotal': subtotal,
        'gst': gst,
        'platform_fee': platform_fee,
        'total_price': total_price,
        'donation_added': donation_added,
        'donation_amount': donation_amount,
        'delivery_address': delivery_address,
        'contact_number': contact_number,
        'selected_payment_method': selected_payment_method,
    }
    logger.debug(f"Rendering checkout page for user {request.user.username} with context: {context}")
    return render(request, 'restaurant/checkout.html', context)

@login_required
def order_confirmation(request, order_id):
    try:
        order = Order.objects.get(order_id=order_id, user=request.user)
        logger.debug(f"Order confirmation for Order ID: {order.order_id}")
        
        # Automatically trigger start_preparation for testing
        def auto_start_preparation():
            time.sleep(5)  # Simulate a delay before the restaurant starts preparation
            order.status = 'pending'  # Ensure status is pending initially
            order.save()
            start_preparation(request, order_id)  # Trigger preparation

        threading.Thread(target=auto_start_preparation, daemon=True).start()
        
        return render(request, 'restaurant/ticket.html', {'order': order})
    except Order.DoesNotExist:
        messages.error(request, "Order not found.")
        return redirect('checkout')

from django.shortcuts import get_object_or_404, render, redirect
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Order, Restaurant, OrderItem, Invoice, DeliveryAgent, MenuItem, UserProfile
from .utils import generate_invoice_pdf, send_invoice_email, geocode_address, send_notification
from datetime import datetime, timedelta
import json
from decimal import Decimal


@login_required
def place_order(request):
    if request.method == 'POST':
        cart = request.session.get('cart', {})
        if not cart:
            messages.error(request, "Your cart is empty.")
            return redirect('cart_view')

        # Calculate totals (for validation, but not stored)
        subtotal = 0
        restaurant = None
        for menu_item_id, quantity in cart.items():
            menu_item = MenuItem.objects.get(id=menu_item_id)
            subtotal += menu_item.price * quantity
            if not restaurant:
                restaurant = menu_item.restaurant
            elif restaurant != menu_item.restaurant:
                messages.error(request, "All items must be from the same restaurant.")
                return redirect('cart_view')

        gst = subtotal * Decimal('0.10')
        platform_fee = Decimal('5.00')
        total_price = subtotal + gst + platform_fee

        # Handle donation
        donation_added = request.POST.get('donation_added') == 'true'
        donation_amount = Decimal('4.00') if donation_added else Decimal('0.00')
        total_price += donation_amount

        # Get payment method
        selected_payment_method = request.POST.get('selected_payment_method', 'Not Selected')
        if selected_payment_method == 'Not Selected':
            messages.error(request, "Please select a payment method.")
            return redirect('checkout')

        # Get delivery details from form
        address = request.POST.get('address')
        contact_number = request.POST.get('contact_number')
        delivery_instructions = request.POST.get('delivery_instructions', '')

        # Geocode the user's address
        user_lat, user_lng = geocode_address(address)

        # Update user profile with new delivery details and coordinates
        user_profile, created = UserProfile.objects.get_or_create(user=request.user)
        user_profile.address = address
        user_profile.contact_number = contact_number
        user_profile.latitude = user_lat
        user_profile.longitude = user_lng
        user_profile.save()

        # Geocode the restaurant's address (assuming restaurant.address exists)
        if not (restaurant.latitude and restaurant.longitude):
            rest_lat, rest_lng = geocode_address(restaurant.address)
            restaurant.latitude = rest_lat
            restaurant.longitude = rest_lng
            restaurant.save()

        # Create the order
        order = Order.objects.create(
            user=request.user,
            restaurant=restaurant,
            address=address,
            contact_number=contact_number,
            delivery_instructions=delivery_instructions,
            donation_amount=donation_amount,
            payment_method=selected_payment_method,
            status='pending'
        )

        # Create order items
        for menu_item_id, quantity in cart.items():
            menu_item = MenuItem.objects.get(id=menu_item_id)
            OrderItem.objects.create(
                order=order,
                menu_item=menu_item,
                quantity=quantity,
                price=menu_item.price
            )

        # Store order_id in session for payment flow
        request.session['current_order_id'] = order.order_id

        # Clear the cart and session variables
        request.session['cart'] = {}
        request.session['donation_added'] = False
        request.session['selected_payment_method'] = None
        request.session.modified = True

        # Send notification to user
        send_notification(
            request.user.id,
            f"Order #{order.order_id} has been placed successfully!"
        )

        # Redirect based on payment method
        if selected_payment_method == 'Cash on Delivery':
            order.status = 'processing'
            order.estimated_delivery_time = datetime.now() + timedelta(minutes=30)
            order.save()
            messages.success(request, "Your order has been placed successfully! You will pay on delivery.")
            return redirect('order_confirmation', order_id=order.order_id)
        else:
            messages.success(request, "Your order has been created! Please complete the payment.")
            return redirect('select_payment')

    return redirect('checkout')

@login_required
def confirm_order(request, order_id):
    order = get_object_or_404(Order, order_id=order_id)
    # Check if the restaurant exists and the requesting user owns it
    if not order.restaurant:
        messages.error(request, "Order has no associated restaurant.")
        return redirect('support')
    if order.restaurant.restaurant_id != request.user.username:  # Assuming restaurant_id matches the username
        messages.error(request, "You are not authorized to confirm this order.")
        return redirect('support')
    order.status = 'processing'
    eta_minutes = calculate_eta(order)  # Get ETA from MapmyIndia API
    order.estimated_delivery_time = timezone.now() + timedelta(minutes=eta_minutes)
    order.save()
    send_notification(
        order.user.id,
        f"Order #{order.order_id} is now being processed."
    )
    messages.success(request, f"Order {order.order_id} confirmed.")
    return redirect('track_order', order_id=order.order_id)

@login_required
def support(request):
    return render(request, 'restaurant/support.html')

@login_required
def support_home(request, order_id=None):
    if order_id:
        try:
            order = Order.objects.get(order_id=order_id, user=request.user)
            order_placed_time = order.created_at
        except Order.DoesNotExist:
            order_placed_time = timezone.now() - timezone.timedelta(hours=4)
    else:
        order_placed_time = timezone.now() - timezone.timedelta(hours=4)

    context = {
        'order_placed_time': order_placed_time,
        'order_id': order_id,
    }
    return render(request, 'restaurant/support_home.html', context)

@login_required
def ticket(request):
    if request.method == 'POST':
        form = TicketForm(request.POST)
        if form.is_valid():
            ticket = form.save()
            logger.debug(f"Ticket created: name={ticket.name}, email={ticket.email}, subject={ticket.subject}, message={ticket.message}")
            try:
                # Validate email address
                validate_email(ticket.email)
                logger.debug(f"Sending email to {ticket.email} with subject: Ticket Submission Confirmation")
                result = send_mail(
                    subject='Ticket Submission Confirmation',
                    message=f'Dear {ticket.name},\n\nThank you for submitting your ticket! We will get back to you within 72 hours.\n\nSubject: {ticket.subject}\nMessage: {ticket.message}\n\nBest regards,\nSupport Team',
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[ticket.email],
                    fail_silently=False,
                )
                logger.info(f"Email sent to {ticket.email}, result: {result}")
                messages.success(request, "Ticket submitted successfully, and a confirmation email has been sent.")
            except ValidationError:
                logger.error(f"Invalid email address: {ticket.email}")
                messages.warning(request, "Ticket submitted, but the email address is invalid. We'll still process your ticket.")
            except Exception as e:
                logger.error(f"Failed to send email to {ticket.email}: {str(e)}")
                messages.warning(request, "Ticket submitted, but we couldn't send the confirmation email. We'll still process your ticket.")
            return redirect('restaurant:ticket_success')
    else:
        form = TicketForm(initial={'order_id': request.GET.get('order_id')})
    return render(request, 'restaurant/ticket.html', {'form': form})

@login_required
def ticket_success(request):
    return render(request, 'restaurant/ticket_success.html')


@login_required
def order_confirmation(request, order_id):
    try:
        order = Order.objects.get(order_id=order_id, user=request.user)
        logger.debug(f"Order confirmation for Order ID: {order.order_id}")
        
        # Ensure initial status is 'pending'
        order.status = 'pending'
        order.save()

        # Automatically trigger start_preparation for testing
        def auto_start_preparation():
            time.sleep(5)  # Simulate a delay before the restaurant starts preparation
            start_preparation(request, order_id)  # Trigger preparation

        threading.Thread(target=auto_start_preparation, daemon=True).start()
        
        return render(request, 'payment/ticket.html', {'order': order})
    except Order.DoesNotExist:
        messages.error(request, "Order not found.")
        return redirect('checkout')

@login_required
def start_preparation(request, order_id):
    order = get_object_or_404(Order, order_id=order_id)
    order.status = 'preparing'
    order.assign_delivery_agent()
    order.save()
    send_notification(
        order.user.id,
        f"Order #{order.order_id} preparation has started."
    )
    try:
        send_mail(
            subject=f'Order #{order.order_id} - Preparation Started',
            message=f'Dear {order.user.username},\n\nYour order #{order.order_id} is now being prepared. You can track its status on our website.\n\nBest regards,\nFoodzz Team',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[order.user.email],
            fail_silently=False,
        )
        logger.info(f"Preparation email sent to {order.user.email} for Order ID: {order.order_id}")
    except Exception as e:
        logger.error(f"Failed to send preparation email to {order.user.email}: {str(e)}")

    def transition_to_shipped():
        time.sleep(30)  # Reduced to 30 seconds for faster testing
        order.status = 'shipped'
        order.save()
        send_notification(
            order.user.id,
            f"Order #{order.order_id} is out for delivery."
        )
        try:
            send_mail(
                subject=f'Order #{order.order_id} - Out for Delivery',
                message=f'Dear {order.user.username},\n\nYour order #{order.order_id} is out for delivery. Track its progress on our website.\n\nBest regards,\nFoodzz Team',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[order.user.email],
                fail_silently=False,
            )
            logger.info(f"Out for delivery email sent to {order.user.email} for Order ID: {order.order_id}")
        except Exception as e:
            logger.error(f"Failed to send out for delivery email to {order.user.email}: {str(e)}")
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f'order_{order_id}',
            {
                'type': 'order_update',
                'data': {
                    'status': order.status,
                    'latitude': order.delivery_agent.latitude if order.delivery_agent else 0,
                    'longitude': order.delivery_agent.longitude if order.delivery_agent else 0,
                    'restaurant_latitude': order.restaurant.latitude if order.restaurant else 0,
                    'restaurant_longitude': order.restaurant.longitude if order.restaurant else 0,
                    'customer_latitude': order.user.userprofile.latitude if hasattr(order.user, 'userprofile') else 0,
                    'customer_longitude': order.user.userprofile.longitude if hasattr(order.user, 'userprofile') else 0,
                    'estimated_delivery': order.estimated_delivery_time.isoformat() if order.estimated_delivery_time else None,
                    'eta_minutes': calculate_eta(order),
                }
            }
        )
    
    threading.Thread(target=transition_to_shipped, daemon=True).start()
    return JsonResponse({
        'status': order.status,
        'delivery_agent': order.delivery_agent.name if order.delivery_agent else None
    })

@login_required
def out_for_delivery(request, order_id):
    order = get_object_or_404(Order, order_id=order_id, delivery_agent__isnull=False)
    order.status = 'shipped'
    order.save()
    send_notification(
        order.user.id,
        f"Order #{order.order_id} is out for delivery."
    )
    try:
        send_mail(
            subject=f'Order #{order.order_id} - Out for Delivery',
            message=f'Dear {order.user.username},\n\nYour order #{order.order_id} is out for delivery. Track its progress on our website.\n\nBest regards,\nFoodzz Team',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[order.user.email],
            fail_silently=False,
        )
        logger.info(f"Out for delivery email sent to {order.user.email} for Order ID: {order.order_id}")
    except Exception as e:
        logger.error(f"Failed to send out for delivery email to {order.user.email}: {str(e)}")
    return JsonResponse({'status': order.status})

@login_required
def mark_delivered(request, order_id):
    order = get_object_or_404(Order, order_id=order_id, delivery_agent__isnull=False)
    order.status = 'delivered'
    if order.delivery_agent:
        order.delivery_agent.is_available = True
        order.delivery_agent.save()
    order.save()

    subtotal = order.calculate_subtotal()
    gst = order.calculate_gst()
    platform_fee = Decimal('5.00')
    donation_amount = order.donation_amount
    total = subtotal + gst + platform_fee + donation_amount
    invoice = Invoice.objects.create(
        order=order,
        subtotal=subtotal,
        gst=gst,
        platform_fee=platform_fee,
        donation_amount=donation_amount,
        total=total
    )
    send_invoice_email(invoice)
    send_notification(
        order.user.id,
        f"Order #{order.order_id} has been delivered!"
    )
    try:
        send_mail(
            subject=f'Order #{order.order_id} - Delivered',
            message=f'Dear {order.user.username},\n\nYour order #{order.order_id} has been delivered. Thank you for choosing Foodzz!\n\nBest regards,\nFoodzz Team',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[order.user.email],
            fail_silently=False,
        )
        logger.info(f"Delivered email sent to {order.user.email} for Order ID: {order.order_id}")
    except Exception as e:
        logger.error(f"Failed to send delivered email to {order.user.email}: {str(e)}")
    return JsonResponse({'status': order.status})

@login_required
def order_summary(request, order_id):
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    return render(request, 'restaurant/payment_summary.html', {'order': order})

@login_required
def track_order(request, order_id):
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    eta_minutes = calculate_eta(order)
    return render(request, 'restaurant/tracking.html', {
        'order': order,
        'calculate_eta': eta_minutes
    })