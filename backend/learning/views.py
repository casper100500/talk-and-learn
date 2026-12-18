from django.db.models import Count
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.viewsets import ReadOnlyModelViewSet

from .models import Exercise, Lesson
from .serializers import (
    AnswerResultSerializer,
    AnswerSerializer,
    HealthSerializer,
    LessonSerializer,
)


@extend_schema(summary="Check that the backend is running", responses={200: HealthSerializer})
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"status": "ok"})


@extend_schema_view(
    list=extend_schema(
        summary="Published lessons with their exercises",
        parameters=[
            OpenApiParameter("language", str, description='Language code, for example "fr".')
        ],
    ),
    retrieve=extend_schema(summary="One lesson with its exercises"),
)
class LessonViewSet(ReadOnlyModelViewSet):
    serializer_class = LessonSerializer
    queryset = Lesson.objects.none()  # tells the API documentation which model this is

    def get_queryset(self):
        lessons = Lesson.objects.filter(is_published=True)
        if language := self.request.query_params.get("language"):
            lessons = lessons.filter(language=language)
        return lessons.annotate(exercise_count=Count("exercises")).prefetch_related("exercises")

    @extend_schema(
        summary="Check a typed answer to one exercise",
        request=AnswerSerializer,
        responses={201: AnswerResultSerializer},
    )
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
