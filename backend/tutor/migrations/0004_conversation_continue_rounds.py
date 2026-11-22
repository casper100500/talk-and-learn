from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tutor", "0003_conversation_language_score"),
    ]

    operations = [
        migrations.AddField(
            model_name="conversation",
            name="max_turns",
            field=models.PositiveSmallIntegerField(default=5),
        ),
        migrations.AddField(
            model_name="conversation",
            name="awaiting_decision",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="modelrun",
            name="purpose",
            field=models.CharField(
                choices=[
                    ("reply", "Reply"),
                    ("check_in", "Continue question"),
                    ("decision", "Continue or stop decision"),
                    ("farewell", "Farewell"),
                ],
                default="reply",
                max_length=20,
            ),
        ),
    ]
