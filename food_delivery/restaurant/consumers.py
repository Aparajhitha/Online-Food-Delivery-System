import json
from channels.generic.websocket import AsyncWebsocketConsumer
from .models import Order
from .utils import calculate_eta

class OrderTrackingConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.order_id = self.scope['url_route']['kwargs']['order_id']
        self.group_name = f'order_{self.order_id}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        
        # Send initial order status
        order = await self.get_order()
        await self.send(text_data=json.dumps({
            'status': order.status,
            'latitude': order.delivery_agent.latitude if order.delivery_agent else 0,
            'longitude': order.delivery_agent.longitude if order.delivery_agent else 0,
            'restaurant_latitude': order.restaurant.latitude,
            'restaurant_longitude': order.restaurant.longitude,
            'customer_latitude': order.user.userprofile.latitude if order.user.userprofile else 0,
            'customer_longitude': order.user.userprofile.longitude if order.user.userprofile else 0,
            'estimated_delivery': order.estimated_delivery_time.isoformat() if order.estimated_delivery_time else None,
            'eta_minutes': calculate_eta(order),
        }))

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        pass

    async def order_update(self, event):
        await self.send(text_data=json.dumps(event['data']))

    async def get_order(self):
        self.order = await Order.objects.select_related('delivery_agent', 'restaurant', 'user__userprofile').aget(order_id=self.order_id)
        return self.order

class UserNotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user_id = self.scope['url_route']['kwargs']['user_id']
        if self.scope['user'].is_authenticated and str(self.scope['user'].id) == self.user_id:
            await self.channel_layer.group_add(f'user_{self.user_id}', self.channel_name)
            await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(f'user_{self.user_id}', self.channel_name)

    async def notify(self, event):
        await self.send(text_data=json.dumps({
            'message': event['message']
        }))