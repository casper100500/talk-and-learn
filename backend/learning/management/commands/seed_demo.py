from django.core.management.base import BaseCommand

from learning.models import Exercise, Lesson


class Command(BaseCommand):
    help = "Create the first demo lesson if it does not exist"

    def handle(self, *args, **options):
        lesson, created = Lesson.objects.get_or_create(
            title="Talking about yesterday",
            defaults={
                "description": "Practise the past simple in a short conversation.",
                "order": 1,
                "is_published": True,
            },
        )
        if not created and not lesson.is_published:
            lesson.is_published = True
            lesson.save(update_fields=["is_published"])

        exercises = [
            {
                "prompt": "Correct this sentence: I go to the cinema yesterday.",
                "expected_answer": "I went to the cinema yesterday.",
                "explanation": "Use 'went', the past form of 'go', with yesterday.",
                "order": 1,
            },
            {
                "prompt": "Complete the sentence: We ___ dinner at home last night. (cook)",
                "expected_answer": "We cooked dinner at home last night.",
                "explanation": "For a regular verb, add -ed: cook becomes cooked.",
                "order": 2,
            },
        ]
        for data in exercises:
            Exercise.objects.get_or_create(
                lesson=lesson,
                prompt=data["prompt"],
                defaults=data,
            )
        self.stdout.write(self.style.SUCCESS("Demo lesson is ready."))

