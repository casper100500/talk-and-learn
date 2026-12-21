from rest_framework import serializers

from .chat_models import is_chat_model
from .languages import DEFAULT_LANGUAGE, LANGUAGE_CHOICES
from .models import TurnTiming


def validate_chat_model(value):
    if value and not is_chat_model(value):
        raise serializers.ValidationError("This model is not installed or too large to chat with.")
    return value


class TutorMessageSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=4000, trim_whitespace=True)
    # True: on goodbye, answer at once and let the finish endpoint run the review.
    defer_review = serializers.BooleanField(default=False)
    # True: the answer is a stream of JSON lines, one per sentence of Mira, then the result.
    stream = serializers.BooleanField(default=False)
    conversation_id = serializers.IntegerField(required=False)
    lesson_id = serializers.IntegerField(required=False)
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, default=DEFAULT_LANGUAGE)
    model = serializers.CharField(
        max_length=100, required=False, allow_blank=True, validators=[validate_chat_model]
    )


class TutorSpeechSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=3000, trim_whitespace=True)
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, default=DEFAULT_LANGUAGE)
    speed = serializers.ChoiceField(choices=("slower", "normal", "faster"), default="normal")


class TutorTranscribeSerializer(serializers.Serializer):
    audio = serializers.FileField()
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, default=DEFAULT_LANGUAGE)


class TutorVoiceSerializer(serializers.Serializer):
    audio = serializers.FileField()
    conversation_id = serializers.IntegerField(required=False)
    lesson_id = serializers.IntegerField(required=False)
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, default=DEFAULT_LANGUAGE)
    model = serializers.CharField(
        max_length=100, required=False, allow_blank=True, validators=[validate_chat_model]
    )


class TutorCallStartSerializer(serializers.Serializer):
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, default=DEFAULT_LANGUAGE)
    model = serializers.CharField(
        max_length=100, required=False, allow_blank=True, validators=[validate_chat_model]
    )


# The serializers below describe response bodies for the API documentation.


class DetailSerializer(serializers.Serializer):
    """An error message."""

    detail = serializers.CharField()
    code = serializers.CharField(required=False)


class CallStartResponseSerializer(serializers.Serializer):
    conversation_id = serializers.IntegerField()
    opening = serializers.CharField(help_text="Mira's greeting, with topic ideas.")
    provider = serializers.CharField()
    model = serializers.CharField()
    latency_ms = serializers.IntegerField()


class MistakeDetailSerializer(serializers.Serializer):
    wrong = serializers.CharField()
    right = serializers.CharField(allow_blank=True)
    why = serializers.CharField(allow_blank=True)
    category = serializers.CharField(help_text='For example "Grammar"; "Other" when unknown.')


class CorrectionSerializer(serializers.Serializer):
    original = serializers.CharField(help_text="What the learner said.")
    better = serializers.CharField(help_text="The corrected sentence.")
    explanation = serializers.CharField(allow_blank=True)
    mistakes = MistakeDetailSerializer(many=True, required=False)


class FeedbackSerializer(serializers.Serializer):
    """The review written at the end of a call."""

    summary = serializers.CharField(allow_blank=True)
    title = serializers.CharField(required=False, allow_blank=True)
    corrections = CorrectionSerializer(many=True)
    reviewed = serializers.BooleanField(
        help_text="False when the AI review could not run; then the call has no result."
    )


class ScoreSerializer(serializers.Serializer):
    """The result of a call, computed in plain code from the review."""

    overall = serializers.IntegerField(
        allow_null=True, help_text="Percentage of answers without a mistake; null without a review."
    )
    label = serializers.CharField(  # type: ignore[assignment]
        allow_blank=True, help_text="Excellent, Good or Poor; empty without a review."
    )
    replies = serializers.IntegerField()
    wrong_replies = serializers.IntegerField(help_text="Answers with at least one mistake.")
    words = serializers.IntegerField()
    unique_words = serializers.IntegerField()
    corrections = serializers.IntegerField()


class TurnResponseSerializer(serializers.Serializer):
    conversation_id = serializers.IntegerField()
    reply = serializers.CharField(help_text="Mira's answer.")
    provider = serializers.CharField()
    model = serializers.CharField()
    latency_ms = serializers.IntegerField()
    turn_count = serializers.IntegerField()
    completed = serializers.BooleanField(help_text="True when the learner said goodbye.")
    feedback = FeedbackSerializer(allow_null=True)
    score = ScoreSerializer(allow_null=True)
    server_ms = serializers.IntegerField()


class VoiceTurnResponseSerializer(TurnResponseSerializer):
    transcript = serializers.CharField(help_text="What Whisper heard.")


class TranscriptSerializer(serializers.Serializer):
    transcript = serializers.CharField()
    server_ms = serializers.IntegerField()


class TurnSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=("user", "assistant"))
    content = serializers.CharField()


class ReviewSerializer(serializers.Serializer):
    conversation_id = serializers.IntegerField()
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES)
    completed_at = serializers.DateTimeField()
    feedback = FeedbackSerializer()
    score = ScoreSerializer()
    turns = TurnSerializer(many=True)


class TurnTimingSerializer(serializers.ModelSerializer):
    class Meta:
        model = TurnTiming
        fields = (
            "total_ms",
            "upload_ms",
            "whisper_ms",
            "first_sentence_ms",
            "reply_ms",
            "voice_ms",
            "streamed",
        )


class QuickCorrectionsSerializer(serializers.Serializer):
    corrections = CorrectionSerializer(many=True)


class AiUsageSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(choices=("openrouter", "openai", "ollama"))
    requests = serializers.IntegerField(allow_null=True)
    rate_limited = serializers.IntegerField()
    free_tier = serializers.BooleanField(required=False, allow_null=True)
    daily_limit = serializers.IntegerField(allow_null=True)


class AiCheckSerializer(serializers.Serializer):
    """The result of the last "check now"."""

    ok = serializers.BooleanField()
    model = serializers.CharField(allow_blank=True)
    error = serializers.CharField(allow_blank=True)
    latency_ms = serializers.IntegerField()
    checked_at = serializers.DateTimeField()


class PracticeForecastSerializer(serializers.Serializer):
    """How long the money lasts with days like the learner's usual practice days."""

    days_counted = serializers.IntegerField(help_text="Practice days the average comes from.")
    calls_per_day = serializers.FloatField()
    per_day = serializers.FloatField()
    per_month = serializers.FloatField(help_text="Practice on 30 days.")
    days_left = serializers.IntegerField(allow_null=True, help_text="null: no limit is set.")
    days_to_reset = serializers.IntegerField()
    resets_on = serializers.DateField()


class SpendingSerializer(serializers.Serializer):
    """What the OpenAI requests cost this month, in US dollars."""

    state = serializers.ChoiceField(choices=("ok", "near", "reached", "no_price"))
    origin = serializers.ChoiceField(
        choices=("openai", "app", "openai_failed"),
        help_text="openai: includes OpenAI's own amounts. app: only what this app counted.",
    )
    limit = serializers.FloatField(allow_null=True)
    left = serializers.FloatField(allow_null=True)
    spent = serializers.FloatField()
    today = serializers.FloatField()
    chat = serializers.FloatField()
    review = serializers.FloatField()
    other = serializers.FloatField()
    elsewhere = serializers.FloatField(help_text="Reported by OpenAI, not counted by this app.")
    per_call = serializers.FloatField(allow_null=True)
    practice = PracticeForecastSerializer(allow_null=True)


class AiOptionSerializer(serializers.Serializer):
    """A provider the learner may choose in the settings."""

    provider = serializers.ChoiceField(choices=("openrouter", "openai", "ollama"))
    ready = serializers.BooleanField(help_text="False: Ollama is not running now.")


class AiStatusSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(choices=("openrouter", "openai", "ollama"))
    options = AiOptionSerializer(many=True)
    automatic = serializers.BooleanField(
        help_text="True when the backend picks a free model by itself (OPENROUTER_MODEL=auto)."
    )
    model = serializers.CharField(allow_blank=True, help_text="The model in use now.")
    last_answer_ms = serializers.IntegerField(allow_null=True)
    last_answer_at = serializers.DateTimeField(allow_null=True)
    free_models = serializers.IntegerField(
        allow_null=True, help_text="How many free models OpenRouter lists."
    )
    free_models_checked_at = serializers.DateTimeField(allow_null=True)
    requests_today = serializers.IntegerField(allow_null=True)
    refused_today = serializers.IntegerField()
    daily_limit = serializers.IntegerField(allow_null=True)
    check = AiCheckSerializer(allow_null=True)
    spending = SpendingSerializer(allow_null=True, help_text="Only with OpenAI.")


class CallSummarySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES)
    completed_at = serializers.DateTimeField()
    title = serializers.CharField(allow_blank=True)
    replies = serializers.IntegerField()
    mistakes = serializers.IntegerField()
    reviewed = serializers.BooleanField()
    result = serializers.CharField(
        allow_blank=True, help_text="Excellent, Good or Poor; empty without a review."
    )


class CallListSerializer(serializers.Serializer):
    calls = CallSummarySerializer(many=True)


class ChatModelSerializer(serializers.Serializer):
    name = serializers.CharField()
    size_gb = serializers.FloatField(allow_null=True)
    parameters = serializers.CharField(allow_blank=True)
    family = serializers.CharField(allow_blank=True)
    default = serializers.BooleanField()


class ChatModelsSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(choices=("openrouter", "openai", "ollama"))
    default = serializers.CharField()
    review_model = serializers.CharField()
    models = ChatModelSerializer(many=True)


class MemoryNoteSerializer(serializers.Serializer):
    conversation_id = serializers.IntegerField()
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES)
    completed_at = serializers.DateTimeField()
    memory = serializers.CharField()


class WeakPointSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    original = serializers.CharField()
    better = serializers.CharField()


class MemorySerializer(serializers.Serializer):
    notes = MemoryNoteSerializer(many=True)
    weak_points = WeakPointSerializer(many=True)


class ForgottenSerializer(serializers.Serializer):
    forgotten = serializers.IntegerField(help_text="How many call notes were removed.")


class ProgressCallSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES)
    completed_at = serializers.DateTimeField()
    score = ScoreSerializer(allow_null=True)


class ProgressCallsSerializer(serializers.Serializer):
    completed = serializers.IntegerField()
    average_score = serializers.IntegerField(allow_null=True)
    best_score = serializers.IntegerField(allow_null=True)
    recent = ProgressCallSerializer(many=True)


class ProgressAnswerSerializer(serializers.Serializer):
    id = serializers.CharField(help_text='For example "lesson-12" or "practice-7".')
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES)
    prompt = serializers.CharField()
    answer = serializers.CharField()
    expected_answer = serializers.CharField()
    is_correct = serializers.BooleanField()
    created_at = serializers.DateTimeField()


class ProgressSentencesSerializer(serializers.Serializer):
    answered = serializers.IntegerField()
    correct = serializers.IntegerField()
    accuracy = serializers.IntegerField(allow_null=True)
    recent = ProgressAnswerSerializer(many=True)


class ProgressMistakesSerializer(serializers.Serializer):
    saved = serializers.IntegerField()
    mastered = serializers.IntegerField()


class ProgressLanguageSerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    calls = serializers.IntegerField()
    average_score = serializers.IntegerField(allow_null=True)
    sentences = serializers.IntegerField()
    accuracy = serializers.IntegerField(allow_null=True)
    mistakes = serializers.IntegerField()
    mastered = serializers.IntegerField()


class ProgressSerializer(serializers.Serializer):
    streak_days = serializers.IntegerField()
    active_days = serializers.IntegerField()
    calls = ProgressCallsSerializer()
    sentences = ProgressSentencesSerializer()
    mistakes = ProgressMistakesSerializer()
    languages = ProgressLanguageSerializer(many=True)
