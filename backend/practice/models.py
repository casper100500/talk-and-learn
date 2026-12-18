from django.conf import settings
from django.db import models

from tutor.languages import LANGUAGE_CHOICES

# Answered correctly this many times, a mistake counts as mastered and is practised last.
MASTERED_AFTER = 2


class Mistake(models.Model):
    """A verified correction from a call review, kept so the learner can practise it later."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="mistakes", on_delete=models.CASCADE
    )
    conversation = models.ForeignKey(
        "tutor.Conversation",
        null=True,
        blank=True,
        related_name="mistakes",
        on_delete=models.SET_NULL,
    )
    language = models.CharField(max_length=5, choices=LANGUAGE_CHOICES)
    original = models.TextField()
    better = models.TextField()
    explanation = models.TextField(blank=True)
    # Normalised "original|better", so the same mistake from two calls is stored once.
    key = models.CharField(max_length=64)
    times_practised = models.PositiveIntegerField(default=0)
    times_correct = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("times_correct", "-created_at")
        constraints = [
            models.UniqueConstraint(fields=("user", "key"), name="unique_mistake_per_user")
        ]

    def __str__(self) -> str:
        return f"{self.original} -> {self.better}"

    @property
    def mastered(self) -> bool:
        return self.times_correct >= MASTERED_AFTER


class PracticeAttempt(models.Model):
    class Kind(models.TextChoices):
        GAP = "gap", "Fill the gap"
        CHOOSE = "choose", "Which is correct?"
        ORDER = "order", "Build the sentence"

    class Source(models.TextChoices):
        CALL = "call", "Mistake from a call"
        LESSON = "lesson", "Lesson sentence"
        QUIZ = "quiz", "AI quiz"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="practice_attempts", on_delete=models.CASCADE
    )
    mistake = models.ForeignKey(
        Mistake, null=True, blank=True, related_name="attempts", on_delete=models.SET_NULL
    )
    exercise = models.ForeignKey(
        "learning.Exercise",
        null=True,
        blank=True,
        related_name="practice_attempts",
        on_delete=models.SET_NULL,
    )
    language = models.CharField(max_length=5, choices=LANGUAGE_CHOICES)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    source = models.CharField(max_length=10, choices=Source.choices)
    prompt = models.TextField()
    answer = models.TextField()
    expected = models.TextField()
    is_correct = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
