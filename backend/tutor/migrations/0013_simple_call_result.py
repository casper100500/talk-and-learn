"""Give finished calls the simple result: a word and the number of answers with a mistake."""

from django.db import migrations


def simplify(apps, schema_editor):
    Conversation = apps.get_model("tutor", "Conversation")
    for call in Conversation.objects.filter(completed_at__isnull=False).iterator():
        score, feedback = call.score or {}, call.feedback or {}
        replies = score.get("replies")
        if replies is None:
            continue
        items = feedback.get("corrections") or []
        wrong = min(replies, len({item.get("original") for item in items}))
        score["wrong_replies"] = wrong
        if feedback.get("reviewed") and replies:
            share = wrong / replies
            score["overall"] = round((1 - share) * 100)
            score["label"] = "Excellent" if share <= 0.1 else "Good" if share <= 0.5 else "Poor"
        else:
            score["overall"], score["label"] = None, ""
        call.score = score
        call.save(update_fields=["score"])


class Migration(migrations.Migration):

    dependencies = [
        ("tutor", "0012_turntiming"),
    ]

    operations = [migrations.RunPython(simplify, migrations.RunPython.noop)]
