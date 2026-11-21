from django.shortcuts import get_object_or_404
from django.utils import timezone
import httpx
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from learning.models import Lesson

from .models import Conversation, ConversationTurn, ModelRun
from .serializers import TutorMessageSerializer, TutorVoiceSerializer
from .services import OPENING_MESSAGE, OllamaTutor, WhisperTranscriber


MAX_LEARNER_TURNS = 5


def get_or_create_conversation(user, data):
    if conversation_id := data.get("conversation_id"):
        return get_object_or_404(Conversation, id=conversation_id, user=user)
    lesson = None
    if lesson_id := data.get("lesson_id"):
        lesson = get_object_or_404(Lesson, id=lesson_id, is_published=True)
    conversation = Conversation.objects.create(user=user, lesson=lesson)
    ConversationTurn.objects.create(
        conversation=conversation,
        role=ConversationTurn.Role.ASSISTANT,
        content=OPENING_MESSAGE,
    )
    return conversation


def complete_conversation(conversation, tutor):
    if not conversation.completed_at:
        conversation.feedback = tutor.feedback(conversation)
        conversation.completed_at = timezone.now()
        conversation.save(update_fields=("feedback", "completed_at", "updated_at"))


def add_tutor_turn(conversation, message, tutor):
    """Save the learner's turn and Mira's answer.

    The call lasts MAX_LEARNER_TURNS learner replies. Mira says goodbye in her answer to
    the second-to-last turn, the learner replies once more, and the call ends with a review.
    """
    ConversationTurn.objects.create(
        conversation=conversation,
        role=ConversationTurn.Role.USER,
        content=message,
    )
    turn_count = conversation.turns.filter(role=ConversationTurn.Role.USER).count()
    completed = turn_count >= MAX_LEARNER_TURNS
    result = {
        "conversation_id": conversation.id,
        "reply": "",
        "provider": "none",
        "model": "",
        "latency_ms": 0,
        "turn_count": turn_count,
        "max_turns": MAX_LEARNER_TURNS,
        "completed": completed,
        "feedback": None,
    }
    if completed:
        complete_conversation(conversation, tutor)
        result["feedback"] = conversation.feedback
        return result

    reply = tutor.reply(conversation, closing=turn_count == MAX_LEARNER_TURNS - 1)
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
    result.update(reply=reply.content, provider=reply.provider, model=reply.model, latency_ms=reply.latency_ms)
    return result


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



class TutorFinishView(APIView):
    """End a call early and return the review the learner sees after hanging up."""

    tutor = OllamaTutor()

    def post(self, request, conversation_id):
        conversation = get_object_or_404(Conversation, id=conversation_id, user=request.user)
        complete_conversation(conversation, self.tutor)
        return Response(
            {
                "conversation_id": conversation.id,
                "feedback": conversation.feedback,
                "turns": [
                    {"role": turn.role, "content": turn.content}
                    for turn in conversation.turns.order_by("created_at", "id")
                ],
            }
        )
