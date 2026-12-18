from rest_framework import serializers

from tutor.languages import LANGUAGE_CHOICES, LANGUAGES

from .models import PracticeAttempt


class AttemptSerializer(serializers.ModelSerializer):
    mistake_id = serializers.IntegerField(required=False, allow_null=True)
    exercise_id = serializers.IntegerField(required=False, allow_null=True)

    class Meta:
        model = PracticeAttempt
        fields = (
            "language",
            "kind",
            "source",
            "prompt",
            "answer",
            "expected",
            "is_correct",
            "mistake_id",
            "exercise_id",
        )

    def validate_language(self, value):
        if value not in LANGUAGES:
            raise serializers.ValidationError("Unknown language.")
        return value


# The serializers below describe request and response bodies for the API documentation.


class AttemptResultSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    is_correct = serializers.BooleanField()


class PracticeExerciseSerializer(serializers.Serializer):
    """One tap-to-answer exercise. "gap" and "choose" have options; "order" has tiles."""

    key = serializers.CharField()
    kind = serializers.ChoiceField(choices=PracticeAttempt.Kind.choices)
    instruction = serializers.CharField()
    sentence = serializers.CharField(required=False, help_text='Only for "gap".')
    options = serializers.ListField(child=serializers.CharField(), required=False)
    tiles = serializers.ListField(child=serializers.CharField(), required=False)
    answer = serializers.CharField()
    source = serializers.ChoiceField(choices=("call", "lesson"))  # type: ignore[assignment]
    mistake_id = serializers.IntegerField(allow_null=True)
    exercise_id = serializers.IntegerField(allow_null=True)
    original = serializers.CharField(help_text="The sentence with the mistake.")
    better = serializers.CharField(help_text="The corrected sentence.")
    explanation = serializers.CharField(allow_blank=True)


class PracticeSessionSerializer(serializers.Serializer):
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES)
    mistakes_saved = serializers.IntegerField()
    exercises = PracticeExerciseSerializer(many=True)


class QuizRequestSerializer(serializers.Serializer):
    language = serializers.ChoiceField(choices=LANGUAGE_CHOICES)
    kind = serializers.ChoiceField(choices=("choice", "build"))


class ChoiceQuizItemSerializer(serializers.Serializer):
    sentence = serializers.CharField(help_text="A sentence with one gap.")
    options = serializers.ListField(child=serializers.CharField())
    answer = serializers.CharField()
    rule = serializers.CharField(allow_blank=True)
    mistake_id = serializers.IntegerField(allow_null=True)


class BuildQuizItemSerializer(serializers.Serializer):
    source = serializers.CharField(  # type: ignore[assignment]
        help_text="The sentence in the learner's native language."
    )
    tiles = serializers.ListField(child=serializers.CharField())
    answer = serializers.CharField()
    accepted = serializers.ListField(
        child=serializers.CharField(), help_text="Every answer that counts as correct."
    )
    rule = serializers.CharField(allow_blank=True)
    mistake_id = serializers.IntegerField(allow_null=True)


class ChoiceQuizSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=("choice",))
    level = serializers.CharField()
    items = ChoiceQuizItemSerializer(many=True)


class BuildQuizSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=("build",))
    level = serializers.CharField()
    items = BuildQuizItemSerializer(many=True)
