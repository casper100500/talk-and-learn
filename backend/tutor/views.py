from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
import httpx
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from learning.models import Lesson

from .models import Conversation, ConversationTurn, ModelRun
from .serializers import TutorMessageSerializer, TutorSpeechSerializer, TutorVoiceSerializer
from .languages import get_language
from .scoring import score_conversation
from .services import OllamaTutor, SpeechSynthesizer, WhisperTranscriber


TURNS_PER_ROUND = 5


def get_or_create_conversation(user, data):
    if conversation_id := data.get("conversation_id"):
        return get_object_or_404(Conversation, id=conversation_id, user=user)
    lesson = None
    if lesson_id := data.get("lesson_id"):
        lesson = get_object_or_404(Lesson, id=lesson_id, is_published=True)
    language = get_language(data.get("language"))
    conversation = Conversation.objects.create(user=user, lesson=lesson, language=language.code)
    ConversationTurn.objects.create(
        conversation=conversation,
        role=ConversationTurn.Role.ASSISTANT,
        content=language.opening,
    )
    return conversation


def complete_conversation(conversation, tutor):
    if not conversation.completed_at:
        conversation.feedback = tutor.feedback(conversation)
        learner_lines = list(
            conversation.turns.filter(role=ConversationTurn.Role.USER)
            .order_by("created_at", "id")
            .values_list("content", flat=True)
        )
        conversation.score = score_conversation(learner_lines, conversation.feedback)
        conversation.completed_at = timezone.now()
        conversation.save(update_fields=("feedback", "score", "completed_at", "updated_at"))


def save_mira_line(conversation, tutor, mode, purpose):
    reply = tutor.reply(conversation, mode=mode)
    ConversationTurn.objects.create(
        conversation=conversation,
        role=ConversationTurn.Role.ASSISTANT,
        content=reply.content,
    )
    ModelRun.objects.create(
        conversation=conversation,
        purpose=purpose,
        provider=reply.provider,
        model=reply.model,
        latency_ms=reply.latency_ms,
        success=reply.success,
        error=reply.error,
    )
    return reply


def add_tutor_turn(conversation, message, tutor):
    """Save the learner's turn and Mira's answer.

    A call runs in rounds of TURNS_PER_ROUND learner replies. On the last reply of a round
    Mira reacts and asks whether to keep talking. The LLM reads the learner's answer: a
    clear wish to stop gets a spoken goodbye and the review; anything else continues the
    conversation for another round.
    """
    ConversationTurn.objects.create(
        conversation=conversation,
        role=ConversationTurn.Role.USER,
        content=message,
    )
    turn_count = conversation.turns.filter(role=ConversationTurn.Role.USER).count()
    result = {
        "conversation_id": conversation.id,
        "reply": "",
        "provider": "none",
        "model": "",
        "latency_ms": 0,
        "turn_count": turn_count,
        "max_turns": conversation.max_turns,
        "check_in": False,
        "decision": None,
        "completed": False,
        "feedback": None,
        "score": None,
    }

    mode, purpose = "chat", ModelRun.Purpose.REPLY
    if conversation.awaiting_decision:
        decision = tutor.wants_to_end(conversation, message)
        ModelRun.objects.create(
            conversation=conversation,
            purpose=ModelRun.Purpose.DECISION,
            provider=decision.provider,
            model=settings.OLLAMA_MODEL,
            latency_ms=decision.latency_ms,
            success=decision.success,
            error=decision.error,
        )
        conversation.awaiting_decision = False
        if decision.end:
            conversation.save(update_fields=("awaiting_decision", "updated_at"))
            reply = save_mira_line(conversation, tutor, "closing", ModelRun.Purpose.FAREWELL)
            complete_conversation(conversation, tutor)
            result.update(
                reply=reply.content,
                provider=reply.provider,
                model=reply.model,
                latency_ms=reply.latency_ms,
                decision="end",
                completed=True,
                feedback=conversation.feedback,
                score=conversation.score,
            )
            return result
        conversation.max_turns = turn_count + TURNS_PER_ROUND
        conversation.save(update_fields=("awaiting_decision", "max_turns", "updated_at"))
        mode, result["decision"] = "continue", "continue"
    elif turn_count >= conversation.max_turns:
        mode, purpose = "check_in", ModelRun.Purpose.CHECK_IN
        conversation.awaiting_decision = True
        conversation.save(update_fields=("awaiting_decision", "updated_at"))
        result["check_in"] = True

    reply = save_mira_line(conversation, tutor, mode, purpose)
    result.update(
        reply=reply.content,
        provider=reply.provider,
        model=reply.model,
        latency_ms=reply.latency_ms,
        max_turns=conversation.max_turns,
    )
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
            transcript = self.transcriber.transcribe(data["audio"], conversation.language)
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            return Response(
                {"detail": f"Speech transcription failed: {exc}"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        result = add_tutor_turn(conversation, transcript, self.tutor)
        result["transcript"] = transcript
        return Response(result, status=status.HTTP_201_CREATED)



def review_payload(conversation):
    return {
        "conversation_id": conversation.id,
        "language": conversation.language,
        "completed_at": conversation.completed_at,
        "feedback": conversation.feedback,
        "score": conversation.score,
        "turns": [
            {"role": turn.role, "content": turn.content}
            for turn in conversation.turns.order_by("created_at", "id")
        ],
    }


class TutorFinishView(APIView):
    """End a call early and return the review the learner sees after hanging up."""

    tutor = OllamaTutor()

    def post(self, request, conversation_id):
        conversation = get_object_or_404(Conversation, id=conversation_id, user=request.user)
        complete_conversation(conversation, self.tutor)
        return Response(review_payload(conversation))


class TutorConversationView(APIView):
    """Reopen the review of a finished call from the progress dashboard."""

    def get(self, request, conversation_id):
        conversation = get_object_or_404(
            Conversation, id=conversation_id, user=request.user, completed_at__isnull=False
        )
        return Response(review_payload(conversation))


class TutorSpeechView(APIView):
    """Speak a line in Mira's voice for the chosen language (WAV audio)."""

    synthesizer = SpeechSynthesizer()

    def get(self, request):
        serializer = TutorSpeechSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            audio = self.synthesizer.synthesize(data["text"], data["language"])
        except httpx.HTTPError as exc:
            return Response(
                {"detail": f"Speech synthesis failed: {exc}"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        response = HttpResponse(audio, content_type="audio/wav")
        response["Cache-Control"] = "private, max-age=3600"
        return response
