"""Each learner chooses who writes Mira's answers, and whether she corrects during the call."""

from django.db import migrations, models


def keep_openai(apps, schema_editor):
    """Learners from before this change keep what they had; new ones must be allowed first."""
    apps.get_model("accounts", "User").objects.update(may_use_openai=True)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_user_levels_user_native_language"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="ai_provider",
            field=models.CharField(
                blank=True,
                choices=[("openrouter", "openrouter"), ("openai", "openai"), ("ollama", "ollama")],
                default="",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="may_use_openrouter",
            field=models.BooleanField(default=True, verbose_name="OpenRouter (free)"),
        ),
        migrations.AddField(
            model_name="user",
            name="may_use_openai",
            field=models.BooleanField(default=False, verbose_name="OpenAI (paid)"),
        ),
        migrations.AddField(
            model_name="user",
            name="may_use_ollama",
            field=models.BooleanField(default=True, verbose_name="Ollama (this computer)"),
        ),
        migrations.AddField(
            model_name="user",
            name="correct_during_call",
            field=models.BooleanField(default=True),
        ),
        migrations.RunPython(keep_openai, migrations.RunPython.noop),
    ]
