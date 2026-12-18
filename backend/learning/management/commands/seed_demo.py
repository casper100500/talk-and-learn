from typing import Any

from django.core.management.base import BaseCommand

from learning.models import Exercise, Lesson
from tutor.languages import LANGUAGES

FIX_THE_SENTENCE = "Each sentence has one mistake. Rewrite it correctly."

LESSONS: list[dict[str, Any]] = [
    {
        "title": "Talking about yesterday",
        "description": "Practise the past simple in a short conversation.",
        "language": "en",
        "order": 1,
        "exercises": [
            (
                "Correct this sentence: I go to the cinema yesterday.",
                "I went to the cinema yesterday.",
                "Use 'went', the past form of 'go', with yesterday.",
            ),
            (
                "Complete the sentence: We ___ dinner at home last night. (cook)",
                "We cooked dinner at home last night.",
                "For a regular verb, add -ed: cook becomes cooked.",
            ),
        ],
    },
    {
        "title": "Fix the sentence: everyday mistakes",
        "description": FIX_THE_SENTENCE,
        "language": "en",
        "order": 2,
        "exercises": [
            (
                "She don't like coffee.",
                "She doesn't like coffee.",
                "With he, she and it, use 'doesn't'.",
            ),
            (
                "I am agree with you.",
                "I agree with you.",
                "'Agree' is a verb, so it does not need 'am'.",
            ),
            (
                "He has 25 years.",
                "He is 25 years old.",
                "In English, age uses 'to be': he is 25 years old.",
            ),
            (
                "We was at home last night.",
                "We were at home last night.",
                "With we, you and they, the past of 'be' is 'were'.",
            ),
            (
                "I have seen him yesterday.",
                "I saw him yesterday.",
                "With a finished time like 'yesterday', use the past simple.",
            ),
            (
                "Can you explain me this word?",
                "Can you explain this word to me?",
                "Say 'explain something to someone'.",
            ),
        ],
    },
    {
        "title": "Corrige la phrase",
        "description": FIX_THE_SENTENCE,
        "language": "fr",
        "order": 1,
        "exercises": [
            (
                "Je suis allé au le cinéma.",
                "Je suis allé au cinéma.",
                "'Au' already means 'à + le', so 'le' is not repeated.",
            ),
            (
                "Elle a parti hier.",
                "Elle est partie hier.",
                "'Partir' uses 'être' in the passé composé, and the participle agrees: partie.",
            ),
            ("Je suis 20 ans.", "J'ai 20 ans.", "In French, age uses 'avoir': j'ai 20 ans."),
            (
                "Il fait froid, je suis froid.",
                "Il fait froid, j'ai froid.",
                "To say you feel cold, use 'avoir froid'.",
            ),
            (
                "Je ne aime pas le café.",
                "Je n'aime pas le café.",
                "'Ne' becomes n' before a vowel.",
            ),
            (
                "Je vais à la France cet été.",
                "Je vais en France cet été.",
                "Use 'en' before feminine country names: en France.",
            ),
        ],
    },
]


class Command(BaseCommand):
    help = (
        "Create the demo lessons (one sentence-correction lesson per language) if they do not exist"
    )

    def handle(self, *args, **options):
        # Lessons of a language that is no longer offered stay in the database but are hidden.
        hidden = (
            Lesson.objects.filter(is_published=True)
            .exclude(language__in=LANGUAGES)
            .update(is_published=False)
        )
        if hidden:
            self.stdout.write(f"Hid {hidden} lesson(s) in languages that are no longer offered.")
        for data in LESSONS:
            lesson, _ = Lesson.objects.get_or_create(
                title=data["title"],
                defaults={
                    "description": data["description"],
                    "language": data["language"],
                    "order": data["order"],
                    "is_published": True,
                },
            )
            changed = [
                field
                for field in ("language", "is_published")
                if getattr(lesson, field) != data.get(field, True)
            ]
            if changed:
                lesson.language = data["language"]
                lesson.is_published = True
                lesson.save(update_fields=changed)
            for order, (prompt, expected_answer, explanation) in enumerate(
                data["exercises"], start=1
            ):
                Exercise.objects.get_or_create(
                    lesson=lesson,
                    prompt=prompt,
                    defaults={
                        "expected_answer": expected_answer,
                        "explanation": explanation,
                        "order": order,
                    },
                )
        self.stdout.write(self.style.SUCCESS(f"{len(LESSONS)} demo lessons are ready."))
