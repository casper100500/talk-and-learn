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
    # Short English note written after the call (topics, personal facts) so Mira can recall
    # it in later calls. Empty until the call is reviewed, or after the learner clears it.
    memory = models.TextField(blank=True)
    # Ollama model the learner picked for Mira's replies in this call; empty = OLLAMA_MODEL.
    chat_model = models.CharField(max_length=100, blank=True)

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
        CHECK_IN = "check_in", "Continue question (older calls)"
        DECISION = "decision", "End-of-call check"
        FAREWELL = "farewell", "Farewell"
        OPENING = "opening", "Opening greeting"

    conversation = models.ForeignKey(
        Conversation, related_name="model_runs", on_delete=models.CASCADE
    )
    purpose = models.CharField(max_length=20, choices=Purpose.choices, default=Purpose.REPLY)
    provider = models.CharField(max_length=50, default="ollama")
    model = models.CharField(max_length=100)
    latency_ms = models.PositiveIntegerField(default=0)
    success = models.BooleanField(default=False)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)


class TurnTiming(models.Model):
    """How long each step of one spoken turn took, as the phone and the server measured it."""

    conversation = models.ForeignKey(Conversation, related_name="timings", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    # From the end of the learner's speech to Mira's first sound: what the learner waits.
    total_ms = models.PositiveIntegerField()
    # Sending the recording to the PC, and Whisper turning it into text.
    upload_ms = models.PositiveIntegerField()
    whisper_ms = models.PositiveIntegerField()
    # Until the phone had Mira's first sentence, and her whole reply.
    first_sentence_ms = models.PositiveIntegerField()
    reply_ms = models.PositiveIntegerField()
    # From the first sentence to the first sound: making or starting the voice.
    voice_ms = models.PositiveIntegerField()
    # True: Mira's sentences were sent one by one.
    streamed = models.BooleanField(default=False)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.total_ms} ms"


class AiUsage(models.Model):
    """Requests sent to an online AI provider per day, shared by every learner of this PC."""

    day = models.DateField()
    provider = models.CharField(max_length=20)
    requests = models.PositiveIntegerField(default=0)
    # Answers "too many requests" (HTTP 429): the provider's free limits were reached.
    rate_limited = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("day", "provider"), name="unique_ai_usage_per_day")
        ]

    def __str__(self) -> str:
        return f"{self.day} {self.provider}: {self.requests}"


class PaidRequest(models.Model):
    """One answered OpenAI request and its price, shared by every learner of this PC."""

    class Purpose(models.TextChoices):
        CHAT = "chat", "Talking with Mira"
        REVIEW = "review", "Call review and notes"
        OTHER = "other", "Quizzes and checks"

    model = models.CharField(max_length=100)
    purpose = models.CharField(max_length=10, choices=Purpose.choices, default=Purpose.CHAT)
    input_tokens = models.PositiveIntegerField()
    output_tokens = models.PositiveIntegerField()
    # US dollars; null when the model had no known price.
    cost = models.DecimalField(max_digits=14, decimal_places=9, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.model} {self.purpose}: ${self.cost}"
