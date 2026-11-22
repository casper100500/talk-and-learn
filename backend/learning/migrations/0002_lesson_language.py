from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("learning", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="lesson",
            name="language",
            field=models.CharField(
                choices=[("en", "English"), ("fr", "French"), ("de", "German")],
                default="en",
                max_length=5,
            ),
        ),
    ]
