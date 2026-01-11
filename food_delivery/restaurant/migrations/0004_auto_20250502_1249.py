from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
           ('restaurant', '0003_order_address_order_contact_number_and_more'),  # Adjust to your latest migration
       ]

    operations = [
           migrations.AlterField(
               model_name='Restaurant',
               name='address',
               field=models.TextField(),
           ),
           migrations.AlterField(
               model_name='Restaurant',
               name='restaurant_id',
               field=models.CharField(max_length=50, unique=True),
           ),
           migrations.AlterField(
               model_name='Restaurant',
               name='password',
               field=models.CharField(max_length=128),
           ),
       ]