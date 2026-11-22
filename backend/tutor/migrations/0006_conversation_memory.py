from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tutor", "0005_remove_conversation_rounds"),
    ]

    operations = [
        migrations.AddField(
            model_name="conversation",
            name="memory",
            field=models.TextField(blank=True),
        ),
    ]
