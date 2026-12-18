from rest_framework import serializers

from .languages import DEFAULT_LANGUAGE, LANGUAGE_CHOICES
from .ollama_models import is_chat_model


def validate_chat_model(value):
    if value and not is_chat_model(value):
        raise serializers.ValidationError("This model is not installed or too large to chat with.")
    return value


class TutorMessageSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=4000, trim_whitespace=True)
    # True: on goodbye, answer at once and let the finish endpoint run the review.
    defer_review = serializers.BooleanField(default=False)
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
