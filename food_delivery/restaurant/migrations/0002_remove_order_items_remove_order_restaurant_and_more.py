from django.db import migrations, models
import uuid
import django.db.models.deletion
from django.conf import settings

def populate_order_id(apps, schema_editor):
    Order = apps.get_model('restaurant', 'Order')
    for order in Order.objects.all():
        order.order_id = uuid.uuid4()
        order.save()

def consolidate_carts(apps, schema_editor):
    Cart = apps.get_model('restaurant', 'Cart')
    User = apps.get_model('auth', 'User')
    for user in User.objects.all():
        carts = Cart.objects.filter(user=user)
        if carts.count() > 1:
            latest_cart = carts.latest('created_at')
            carts.exclude(id=latest_cart.id).delete()

def set_default_user(apps, schema_editor):
    Order = apps.get_model('restaurant', 'Order')
    User = apps.get_model('auth', 'User')
    default_user = User.objects.first()
    if default_user:
        for order in Order.objects.all():
            if not order.user_id:
                order.user = default_user
                order.save()

class Migration(migrations.Migration):
    dependencies = [
        ('restaurant', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(populate_order_id, reverse_code=migrations.RunPython.noop),
        migrations.AddField(
            model_name='Order',
            name='order_id',
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
        migrations.AddField(
            model_name='Order',
            name='total_price',
            field=models.DecimalField(decimal_places=2, default=0.00, max_digits=10),
        ),
        migrations.RemoveField(
            model_name='Order',
            name='items',
        ),
        migrations.RemoveField(
            model_name='Order',
            name='restaurant',
        ),
        migrations.AddField(
            model_name='Order',
            name='user',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                to=settings.AUTH_USER_MODEL,
                null=True,
            ),
        ),
        migrations.RunPython(set_default_user, reverse_code=migrations.RunPython.noop),
        migrations.AlterField(
            model_name='Order',
            name='user',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(consolidate_carts, reverse_code=migrations.RunPython.noop),
        migrations.AlterField(
            model_name='Cart',
            name='user',
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='cart',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.CreateModel(
            name='OrderItem',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('quantity', models.PositiveIntegerField()),
                ('price', models.DecimalField(decimal_places=2, max_digits=10)),
                ('menu_item', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='restaurant.menuitem')),
                ('order', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='order_items', to='restaurant.order')),
            ],
        ),
    ]