from django.core.management.base import BaseCommand

from tutor.models import Conversation
from tutor.services import OllamaTutor


class Command(BaseCommand):
    help = "Write Mira's memory notes for the latest finished calls that do not have one yet."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit", type=int, default=5, help="How many of the latest calls to cover."
        )

    def handle(self, *args, **options):
        tutor = OllamaTutor()
        calls = Conversation.objects.filter(completed_at__isnull=False).order_by("-completed_at")[
            : options["limit"]
        ]
        for call in calls:
            if call.memory:
                self.stdout.write(f"  call {call.id}: already remembered")
                continue
            note = tutor.remember(call)
            if not note:
                self.stdout.write(
                    self.style.WARNING(
                        f"  call {call.id}: no note (Ollama unavailable or nothing said)"
                    )
                )
                continue
            Conversation.objects.filter(id=call.id).update(memory=note)
            self.stdout.write(self.style.SUCCESS(f"  call {call.id} [{call.language}]: {note}"))
