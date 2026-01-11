from django.db import migrations, models
import uuid

def populate_order_id(apps, schema_editor):
    # Get the historical version of the Order model
    Order = apps.get_model('restaurant', 'Order')
    # Update all existing orders with a unique order_id
    for order in Order.objects.all():
        order.order_id = str(uuid.uuid4())
        order.save()

class Migration(migrations.Migration):
    dependencies = [
        ('restaurant', '0005_remove_order_order_id_remove_order_total_price_and_more'),
    ]

    operations = [
        # Step 1: Add the order_id field without the UNIQUE constraint
        migrations.AddField(
            model_name='Order',
            name='order_id',
            field=models.CharField(blank=True, editable=False, max_length=36, default=''),  # No unique=True yet
            preserve_default=False,
        ),
        # Step 2: Populate the order_id field with unique UUIDs
        migrations.RunPython(
            populate_order_id,
            reverse_code=migrations.RunPython.noop,  # No reverse operation needed
        ),
        # Step 3: Add the UNIQUE constraint to the order_id field
        migrations.AlterField(
            model_name='Order',
            name='order_id',
            field=models.CharField(blank=True, editable=False, max_length=36, unique=True),
        ),
    ]