from django.conf import settings
from django.db import models

from learning.models import Lesson

from .languages import DEFAULT_LANGUAGE, LANGUAGE_CHOICES


class Conversation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    language = models.CharField(max_length=5, choices=LANGUAGE_CHOICES, default=DEFAULT_LANGUAGE)
    feedback = models.JSONField(default=dict, blank=True)
    score = models.JSONField(default=dict, blank=True)
    # Learner replies before Mira asks whether to continue; grows by a round each time they do.
    max_turns = models.PositiveSmallIntegerField(default=5)
    # True after Mira asked "continue or stop?" until the learner's answer is decided.
    awaiting_decision = models.BooleanField(default=False)

    class Meta:
        ordering = ("-updated_at",)

    def __str__(self) -> str:
        return f"{self.user} at {self.created_at:%Y-%m-%d %H:%M}"


class ConversationTurn(models.Model):
    class Role(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"

    conversation = models.ForeignKey(Conversation, related_name="turns", on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=Role.choices)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")


class ModelRun(models.Model):
    class Purpose(models.TextChoices):
        REPLY = "reply", "Reply"
        CHECK_IN = "check_in", "Continue question"
        DECISION = "decision", "Continue or stop decision"
        FAREWELL = "farewell", "Farewell"

    conversation = models.ForeignKey(Conversation, related_name="model_runs", on_delete=models.CASCADE)
    purpose = models.CharField(max_length=20, choices=Purpose.choices, default=Purpose.REPLY)
    provider = models.CharField(max_length=50, default="ollama")
    model = models.CharField(max_length=100)
    latency_ms = models.PositiveIntegerField(default=0)
    success = models.BooleanField(default=False)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

