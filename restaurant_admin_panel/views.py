from django.shortcuts import render, redirect
from django.contrib import messages
from restaurant.models import Restaurant, MenuItem
from django.http import HttpResponseRedirect

def homepage(request):
    return render(request, 'restaurant_admin_panel/home.html')

def admin_login(request):
    if request.method == 'POST':
        restaurant_id = request.POST.get('restaurant_id')
        password = request.POST.get('password')
        try:
            restaurant = Restaurant.objects.get(restaurant_id=restaurant_id)
            if restaurant.check_password(password):
                request.session['restaurant_id'] = restaurant.id
                return redirect('restaurant_admin:admin_home')
            else:
                messages.error(request, 'Invalid restaurant ID or password')
        except Restaurant.DoesNotExist:
            messages.error(request, 'Invalid restaurant ID or password')
    return render(request, 'restaurant_admin_panel/admin_login.html')

def admin_home(request):
    if 'restaurant_id' not in request.session:
        return redirect('restaurant_admin:admin_login')
    restaurant = Restaurant.objects.get(id=request.session['restaurant_id'])
    return render(request, 'restaurant_admin_panel/admin_home.html', {
        'restaurant': restaurant
    })

def admin_dashboard(request):
    if 'restaurant_id' not in request.session:
        return redirect('restaurant_admin:admin_login')
    
    restaurant = Restaurant.objects.get(id=request.session['restaurant_id'])
    menu_items = restaurant.menu_items.all()
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'add':
            name = request.POST.get('name')
            description = request.POST.get('description')
            price = request.POST.get('price')
            available = request.POST.get('available') == 'on'
            image = request.FILES.get('image')
            MenuItem.objects.create(
                restaurant=restaurant,
                name=name,
                description=description,
                price=price,
                available=available,
                image=image
            )
            messages.success(request, 'Food item added successfully')
        
        elif action == 'remove':
            item_id = request.POST.get('item_id')
            MenuItem.objects.filter(id=item_id, restaurant=restaurant).delete()
            messages.success(request, 'Food item removed successfully')
        
        return HttpResponseRedirect(request.path_info)
    
    return render(request, 'restaurant_admin_panel/admin_dashboard.html', {
        'restaurant': restaurant,
        'menu_items': menu_items
    })

def add_item(request):
    if 'restaurant_id' not in request.session:
        return redirect('restaurant_admin:admin_login')
    
    restaurant = Restaurant.objects.get(id=request.session['restaurant_id'])
    
    if request.method == 'POST':
        name = request.POST.get('name')
        description = request.POST.get('description')
        price = request.POST.get('price')
        available = request.POST.get('available') == 'on'
        image = request.FILES.get('image')
        MenuItem.objects.create(
            restaurant=restaurant,
            name=name,
            description=description,
            price=price,
            available=available,
            image=image
        )
        messages.success(request, 'Food item added successfully')
        return redirect('restaurant_admin:admin_dashboard')
    
    return render(request, 'restaurant_admin_panel/add_item.html')

def remove_item(request):
    if 'restaurant_id' not in request.session:
        return redirect('restaurant_admin:admin_login')
    
    restaurant = Restaurant.objects.get(id=request.session['restaurant_id'])
    menu_items = restaurant.menu_items.all()
    
    if request.method == 'POST':
        item_id = request.POST.get('item_id')
        MenuItem.objects.filter(id=item_id, restaurant=restaurant).delete()
        messages.success(request, 'Food item removed successfully')
        return redirect('restaurant_admin:admin_dashboard')
    
    return render(request, 'restaurant_admin_panel/remove_item.html', {
        'menu_items': menu_items
    })

def update_item(request):
    if 'restaurant_id' not in request.session:
        return redirect('restaurant_admin:admin_login')
    
    restaurant = Restaurant.objects.get(id=request.session['restaurant_id'])
    menu_items = restaurant.menu_items.all()
    
    if request.method == 'POST':
        item_id = request.POST.get('item_id')
        new_price = request.POST.get('new_price')
        new_description = request.POST.get('new_description')
        available = request.POST.get('available') == 'on'
        image = request.FILES.get('image')
        item = MenuItem.objects.get(id=item_id, restaurant=restaurant)
        item.price = new_price
        item.description = new_description
        item.available = available
        if image:
            item.image = image
        item.save()
        messages.success(request, 'Menu item updated successfully')
        return redirect('restaurant_admin:admin_dashboard')
    
    return render(request, 'restaurant_admin_panel/update.html', {
        'menu_items': menu_items
    })

def logout(request):
    request.session.flush()
    return redirect('restaurant_admin:admin_login')