from django.db import migrations, models


class Migration(migrations.Migration):
    """Calls no longer run in rounds: the learner ends them by saying goodbye."""

    dependencies = [
        ("tutor", "0004_conversation_continue_rounds"),
    ]

    operations = [
        migrations.RemoveField(model_name="conversation", name="max_turns"),
        migrations.RemoveField(model_name="conversation", name="awaiting_decision"),
        migrations.AlterField(
            model_name="modelrun",
            name="purpose",
            field=models.CharField(
                choices=[
                    ("reply", "Reply"),
                    ("check_in", "Continue question (older calls)"),
                    ("decision", "End-of-call check"),
                    ("farewell", "Farewell"),
                ],
                default="reply",
                max_length=20,
            ),
        ),
    ]
