function addToCart(menuItemId, quantity = 1) {
    console.log(`Adding item ${menuItemId} with quantity ${quantity}`);
    const csrftoken = getCookie('csrftoken');
    console.log('CSRF Token:', csrftoken);
    if (!csrftoken) {
        console.error('CSRF token not found. Please refresh the page.');
        alert('CSRF token not found. Please refresh the page.');
        return;
    }

    const payload = {
        menu_item_id: menuItemId,
        quantity: quantity,
        customizations: ''
    };
    console.log('Request payload:', payload);

    fetch('/cart/add/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrftoken
        },
        body: JSON.stringify(payload)
    })
    .then(response => {
        console.log('Response status:', response.status, 'Status text:', response.statusText);
        if (!response.ok) {
            if (response.status === 403) {
                throw new Error('Please log in to add items to your cart.');
            }
            if (response.status === 400) {
                return response.json().then(data => {
                    console.error('Server error:', data);
                    throw new Error(data.error || 'Invalid request');
                });
            }
            if (response.status === 500) {
                return response.json().then(data => {
                    console.error('Server internal error:', data);
                    throw new Error(data.error || 'Unable to add item to cart. Please try again later.');
                });
            }
            throw new Error(`HTTP error! Status: ${response.status} ${response.statusText}`);
        }
        return response.json();
    })
    .then(data => {
        console.log('Server response:', data);
        if (data.success) {
            const cartCountElement = document.getElementById('cart-count');
            if (cartCountElement) {
                cartCountElement.textContent = data.cart_count;
            } else {
                console.warn('Cart count element not found');
            }
            alert(data.message || 'Item added to cart!');
        } else {
            console.error('Failed to add item:', data.error);
            alert(data.error || 'Failed to add item to cart');
        }
    })
    .catch(error => {
        console.error('Error adding to cart:', error);
        alert(`An error occurred: ${error.message}`);
    });
}

function increaseQuantity(itemId) {
    console.log(`Increasing quantity for item ${itemId}`);
    const quantityElement = document.getElementById(`quantity-${itemId}`);
    const currentQuantity = parseInt(quantityElement.innerText);
    
    quantityElement.innerText = currentQuantity + 1;

    fetch('/cart/update/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({ cart_item_id: itemId, action: 'increase' })
    })
    .then(response => {
        console.log('Update response status:', response.status);
        if (!response.ok) {
            return response.json().then(data => {
                throw new Error(data.error || `HTTP error! Status: ${response.status}`);
            });
        }
        return response.json();
    })
    .then(data => {
        console.log('Update response data:', data);
        if (data.success) {
            document.getElementById('cart-count').textContent = data.cart_count;
            document.getElementById('subtotal-price').textContent = `₹${data.subtotal.toFixed(2)}`;
            document.getElementById('gst-price').textContent = `₹${data.gst.toFixed(2)}`;
            document.getElementById('platform-fee').textContent = `₹${data.platform_fee.toFixed(2)}`;
            document.getElementById('total-price').textContent = `₹${data.total.toFixed(2)}`;
            const itemTotalElement = document.getElementById(`item-total-${itemId}`);
            if (itemTotalElement) {
                itemTotalElement.textContent = `₹${data.item_total.toFixed(2)}`;
            }
            console.log(`Increased quantity for item ${itemId}: ${currentQuantity + 1}`);
        } else {
            quantityElement.innerText = currentQuantity;
            alert(data.error || 'Failed to update quantity');
        }
    })
    .catch(error => {
        quantityElement.innerText = currentQuantity;
        console.error('Error increasing quantity:', error);
        alert(`An error occurred while updating quantity: ${error.message}`);
    });
}

function decreaseQuantity(itemId) {
    console.log(`Decreasing quantity for item ${itemId}`);
    const quantityElement = document.getElementById(`quantity-${itemId}`);
    const currentQuantity = parseInt(quantityElement.innerText);
    
    if (currentQuantity > 1) {
        quantityElement.innerText = currentQuantity - 1;

        fetch('/cart/update/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({ cart_item_id: itemId, action: 'decrease' })
        })
        .then(response => {
            console.log('Update response status:', response.status);
            if (!response.ok) {
                return response.json().then(data => {
                    throw new Error(data.error || `HTTP error! Status: ${response.status}`);
                });
            }
            return response.json();
        })
        .then(data => {
            console.log('Update response data:', data);
            if (data.success) {
                document.getElementById('cart-count').textContent = data.cart_count;
                document.getElementById('subtotal-price').textContent = `₹${data.subtotal.toFixed(2)}`;
                document.getElementById('gst-price').textContent = `₹${data.gst.toFixed(2)}`;
                document.getElementById('platform-fee').textContent = `₹${data.platform_fee.toFixed(2)}`;
                document.getElementById('total-price').textContent = `₹${data.total.toFixed(2)}`;
                const itemTotalElement = document.getElementById(`item-total-${itemId}`);
                if (itemTotalElement) {
                    itemTotalElement.textContent = `₹${data.item_total.toFixed(2)}`;
                }
                console.log(`Decreased quantity for item ${itemId}: ${currentQuantity - 1}`);
            } else {
                quantityElement.innerText = currentQuantity;
                alert(data.error || 'Failed to update quantity');
            }
        })
        .catch(error => {
            quantityElement.innerText = currentQuantity;
            console.error('Error decreasing quantity:', error);
            alert(`An error occurred while updating quantity: ${error.message}`);
        });
    } else {
        removeFromCart(itemId);
    }
}

function removeFromCart(cartItemId) {
    console.log(`Removing item ${cartItemId}`);
    fetch(`/cart/remove/${cartItemId}/`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        }
    })
    .then(response => {
        console.log('Remove response status:', response.status);
        if (!response.ok) {
            return response.json().then(data => {
                throw new Error(data.error || `HTTP error! Status: ${response.status}`);
            });
        }
        return response.json();
    })
    .then(data => {
        console.log('Remove response data:', data);
        if (data.success) {
            document.getElementById('cart-count').textContent = data.cart_count;
            location.reload();
        } else {
            alert(data.error || 'Failed to remove item');
        }
    })
    .catch(error => {
        console.error('Error removing item:', error);
        alert(`An error occurred while removing item: ${error.message}`);
    });
}

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

document.addEventListener('DOMContentLoaded', () => {
    const addToCartButtons = document.querySelectorAll('.add-to-cart');
    console.log('Found Add to Cart buttons:', addToCartButtons.length);
    addToCartButtons.forEach(button => {
        button.addEventListener('click', () => {
            console.log('Add to Cart button clicked!');
            const menuItemId = button.getAttribute('data-menu-item-id');
            const quantity = parseInt(button.getAttribute('data-quantity') || '1');
            console.log('Menu Item ID:', menuItemId, 'Quantity:', quantity);
            addToCart(menuItemId, quantity);
        });
    });

    document.querySelectorAll('.quantity-controls button, button[data-action="remove"]').forEach(button => {
        button.addEventListener('click', () => {
            const action = button.getAttribute('data-action');
            const itemId = button.getAttribute('data-id');
            console.log(`Button clicked: action=${action}, itemId=${itemId}`);
            if (action === 'increase') {
                increaseQuantity(itemId);
            } else if (action === 'decrease') {
                decreaseQuantity(itemId);
            } else if (action === 'remove') {
                removeFromCart(itemId);
            }
        });
    });
});