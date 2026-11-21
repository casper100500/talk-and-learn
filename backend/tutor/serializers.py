from rest_framework import serializers

from .languages import DEFAULT_LANGUAGE, LANGUAGE_CHOICES


class TutorMessageSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=4000, trim_whitespace=True)
    conversation_id = serializers.IntegerField(required=False)
    lesson_id = serializers.IntegerField(required=False)
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, default=DEFAULT_LANGUAGE)


class TutorSpeechSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=1000, trim_whitespace=True)
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, default=DEFAULT_LANGUAGE)


class TutorVoiceSerializer(serializers.Serializer):
    audio = serializers.FileField()
    conversation_id = serializers.IntegerField(required=False)
    lesson_id = serializers.IntegerField(required=False)
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES, default=DEFAULT_LANGUAGE)

