from django.shortcuts import get_object_or_404
from django.utils import timezone
import httpx
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from learning.models import Lesson

from .models import Conversation, ConversationTurn, ModelRun
from .serializers import TutorMessageSerializer, TutorVoiceSerializer
from .services import OllamaTutor, WhisperTranscriber


MAX_LEARNER_TURNS = 10


def get_or_create_conversation(user, data):
    if conversation_id := data.get("conversation_id"):
        return get_object_or_404(Conversation, id=conversation_id, user=user)
    lesson = None
    if lesson_id := data.get("lesson_id"):
        lesson = get_object_or_404(Lesson, id=lesson_id, is_published=True)
    return Conversation.objects.create(user=user, lesson=lesson)


def add_tutor_turn(conversation, message, tutor):
    ConversationTurn.objects.create(
        conversation=conversation,
        role=ConversationTurn.Role.USER,
        content=message,
    )
    reply = tutor.reply(conversation)
    ConversationTurn.objects.create(
        conversation=conversation,
        role=ConversationTurn.Role.ASSISTANT,
        content=reply.content,
    )
    ModelRun.objects.create(
        conversation=conversation,
        provider=reply.provider,
        model=reply.model,
        latency_ms=reply.latency_ms,
        success=reply.success,
        error=reply.error,
    )
    turn_count = conversation.turns.filter(role=ConversationTurn.Role.USER).count()
    completed = turn_count >= MAX_LEARNER_TURNS
    if completed and not conversation.completed_at:
        conversation.feedback = tutor.feedback(conversation)
        conversation.completed_at = timezone.now()
        conversation.save(update_fields=("feedback", "completed_at", "updated_at"))
    return {
        "conversation_id": conversation.id,
        "reply": reply.content,
        "provider": reply.provider,
        "model": reply.model,
        "latency_ms": reply.latency_ms,
        "turn_count": turn_count,
        "max_turns": MAX_LEARNER_TURNS,
        "completed": completed,
        "feedback": conversation.feedback if completed else None,
    }


class TutorMessageView(APIView):
    tutor = OllamaTutor()

    def post(self, request):
        serializer = TutorMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        conversation = get_or_create_conversation(request.user, data)
        return Response(add_tutor_turn(conversation, data["message"], self.tutor), status=status.HTTP_201_CREATED)


class TutorVoiceView(APIView):
    tutor = OllamaTutor()
    transcriber = WhisperTranscriber()

    def post(self, request):
        serializer = TutorVoiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        conversation = get_or_create_conversation(request.user, data)
        if conversation.completed_at:
            return Response({"detail": "This conversation is already complete."}, status=status.HTTP_409_CONFLICT)
        try:
            transcript = self.transcriber.transcribe(data["audio"])
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            return Response(
                {"detail": f"Speech transcription failed: {exc}"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        result = add_tutor_turn(conversation, transcript, self.tutor)
        result["transcript"] = transcript
        return Response(result, status=status.HTTP_201_CREATED)

