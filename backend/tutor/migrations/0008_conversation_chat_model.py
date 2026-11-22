from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tutor", "0007_remove_german"),
    ]

    operations = [
        migrations.AddField(
            model_name="conversation",
            name="chat_model",
            field=models.CharField(blank=True, max_length=100),
        ),
    ]
