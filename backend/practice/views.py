from django.db.models import F
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from learning.models import Exercise
from tutor.languages import LANGUAGES, get_language

from .models import Mistake, PracticeAttempt
from .services import build_session


class PracticeSessionView(APIView):
    """GET ?language=fr -> a mixed set of tap-to-answer exercises built from the learner's mistakes."""

    def get(self, request):
        code = request.query_params.get("language", "")
        if code not in LANGUAGES:
            return Response({"language": ["Unknown language."]}, status=status.HTTP_400_BAD_REQUEST)
        mistakes = Mistake.objects.filter(user=request.user, language=code)
        return Response(
            {
                "language": get_language(code).code,
                "mistakes_saved": mistakes.count(),
                "exercises": build_session(request.user, code),
            }
        )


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


class MistakeView(APIView):
    """DELETE: the learner reports a correction as wrong; it is removed and never practised again.

    The call's stored review is left as it was; its attempts keep their answers.
    """

    def delete(self, request, mistake_id):
        deleted, _ = Mistake.objects.filter(id=mistake_id, user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT if deleted else status.HTTP_404_NOT_FOUND)


class PracticeAttemptView(APIView):
    """Record one answer; a mistake answered correctly often enough counts as mastered."""

    def post(self, request):
        serializer = AttemptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        mistake = None
        if mistake_id := data.pop("mistake_id", None):
            mistake = Mistake.objects.filter(id=mistake_id, user=request.user).first()
        exercise = None
        if exercise_id := data.pop("exercise_id", None):
            exercise = Exercise.objects.filter(id=exercise_id).first()
        attempt = PracticeAttempt.objects.create(
            user=request.user, mistake=mistake, exercise=exercise, **data
        )
        if mistake:
            Mistake.objects.filter(id=mistake.id).update(
                times_practised=F("times_practised") + 1,
                times_correct=F("times_correct") + (1 if attempt.is_correct else 0),
            )
        return Response(
            {"id": attempt.id, "is_correct": attempt.is_correct}, status=status.HTTP_201_CREATED
        )


class QuizView(APIView):
    """POST {language, kind: choice|build} -> an AI-written quiz on the learner's mistakes and level."""

    def post(self, request):
        from .quizzes import make_quiz

        code = request.data.get("language", "")
        kind = request.data.get("kind", "")
        if code not in LANGUAGES or kind not in ("choice", "build"):
            return Response(
                {"detail": "Unknown language or quiz kind."}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            return Response(make_quiz(request.user, code, kind))
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
