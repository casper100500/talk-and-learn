from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("tutor", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="conversation",
            name="completed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="conversation",
            name="feedback",
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
