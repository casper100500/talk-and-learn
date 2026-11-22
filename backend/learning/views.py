from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.viewsets import ReadOnlyModelViewSet

from .models import Exercise, Lesson
from .serializers import AnswerSerializer, LessonSerializer


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"status": "ok"})


class LessonViewSet(ReadOnlyModelViewSet):
    serializer_class = LessonSerializer

    def get_queryset(self):
        lessons = Lesson.objects.filter(is_published=True)
        if language := self.request.query_params.get("language"):
            lessons = lessons.filter(language=language)
        return lessons.annotate(exercise_count=Count("exercises")).prefetch_related("exercises")

    @action(detail=True, methods=["post"])
    def answer(self, request, pk=None):
        lesson = self.get_object()
        input_serializer = AnswerSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        exercise = get_object_or_404(
            Exercise,
            id=input_serializer.validated_data["exercise_id"],
            lesson=lesson,
        )
        serializer = AnswerSerializer(
            data=request.data,
            context={"exercise": exercise, "user": request.user},
        )
        serializer.is_valid(raise_exception=True)
        attempt = serializer.save()
        return Response(
            {
                "is_correct": attempt.is_correct,
                "expected_answer": exercise.expected_answer,
                "explanation": exercise.explanation,
            },
            status=status.HTTP_201_CREATED,
        )

