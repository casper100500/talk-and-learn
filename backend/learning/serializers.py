import re

from rest_framework import serializers

from .models import Attempt, Exercise, Lesson


class ExerciseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Exercise
        fields = ("id", "prompt", "order")


class LessonSerializer(serializers.ModelSerializer):
    exercises = ExerciseSerializer(many=True, read_only=True)
    exercise_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Lesson
        fields = ("id", "title", "description", "language", "order", "exercise_count", "exercises")


class AnswerSerializer(serializers.Serializer):
    exercise_id = serializers.IntegerField()
    answer = serializers.CharField(allow_blank=False, trim_whitespace=True)

    @staticmethod
    def normalize(value: str) -> str:
        # Phone keyboards often type the typographic apostrophe (’) in "j’ai" or "don’t".
        value = value.lower().replace("’", "'")
        return re.sub(r"[^\w']+", " ", value, flags=re.UNICODE).strip()

    def save(self, **kwargs):
        exercise = self.context["exercise"]
        user = self.context["user"]
        answer = self.validated_data["answer"]
        is_correct = self.normalize(answer) == self.normalize(exercise.expected_answer)
        return Attempt.objects.create(
            user=user,
            exercise=exercise,
            answer=answer,
            is_correct=is_correct,
        )


# The serializers below describe response bodies for the API documentation.


class HealthSerializer(serializers.Serializer):
    status = serializers.CharField(default="ok")


class AnswerResultSerializer(serializers.Serializer):
    is_correct = serializers.BooleanField()
    expected_answer = serializers.CharField()
    explanation = serializers.CharField(allow_blank=True)
