import asyncio
import json
import queue
import threading
from contextvars import copy_context
from time import perf_counter

import httpx
from django.core.handlers.asgi import ASGIRequest
from django.http import HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from learning.models import Lesson
from practice.services import record_call_mistakes

from .ai_status import (
    FREE_TIER_DAILY,
    PAID_TIER_DAILY,
    ai_status,
    check_ai,
    openrouter_free_tier,
)
from .chat_models import chat_models, default_chat_model, provider, review_model
from .grammar import quick_corrections, warm_up
from .languages import get_language
from .llm.choice import LearnersProviderMixin
from .memory import recent_notes, weak_points
from .models import Conversation, ConversationTurn, ModelRun
from .scoring import score_conversation
from .serializers import (
    AiStatusSerializer,
    AiUsageSerializer,
    CallListSerializer,
    CallStartResponseSerializer,
    ChatModelsSerializer,
    DetailSerializer,
    ForgottenSerializer,
    MemorySerializer,
    QuickCorrectionsSerializer,
    ReviewSerializer,
    TranscriptSerializer,
    TurnResponseSerializer,
    TurnTimingSerializer,
    TutorCallStartSerializer,
    TutorMessageSerializer,
    TutorSpeechSerializer,
    TutorTranscribeSerializer,
    TutorVoiceSerializer,
    VoiceTurnResponseSerializer,
)
from .services import Tutor, chat_model_for, in_worker_thread, split_sentences
from .speech import SpeechSynthesizer, WhisperTranscriber

LANGUAGE_PARAMETER = OpenApiParameter(
    "language", str, description='Language code, for example "fr". English by default.'
)


def get_or_create_conversation(user, data, opening=None):
    """The call to continue (switching to the picked model if it changed) or a new one.

    opening: Mira's first line for a new call; the language's fixed greeting by default."""
    model = data.get("model") or ""
    if conversation_id := data.get("conversation_id"):
        conversation = get_object_or_404(Conversation, id=conversation_id, user=user)
        if model and model != conversation.chat_model:
            conversation.chat_model = model
            conversation.save(update_fields=("chat_model", "updated_at"))
        return conversation
    lesson = None
    if lesson_id := data.get("lesson_id"):
        lesson = get_object_or_404(Lesson, id=lesson_id, is_published=True)
    language = get_language(data.get("language"))
    conversation = Conversation.objects.create(
        user=user, lesson=lesson, language=language.code, chat_model=model
    )
    ConversationTurn.objects.create(
        conversation=conversation,
        role=ConversationTurn.Role.ASSISTANT,
        content=opening or language.opening,
    )
    return conversation


class TutorCallStartView(LearnersProviderMixin, APIView):
    """Start a call while the phone shows it ringing: Mira greets the learner and suggests
    topics, written for them (memory of earlier calls, mistakes they still make)."""

    tutor = Tutor()

    @extend_schema(
        summary="Start a call: Mira greets the learner",
        request=TutorCallStartSerializer,
        responses={201: CallStartResponseSerializer},
    )
    def post(self, request):
        serializer = TutorCallStartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        model = data.get("model") or default_chat_model()
        warm_up(data["language"])
        reply = self.tutor.opening(request.user, data["language"], model)
        conversation = get_or_create_conversation(request.user, data, opening=reply.content)
        ModelRun.objects.create(
            conversation=conversation,
            purpose=ModelRun.Purpose.OPENING,
            provider=reply.provider,
            model=reply.model,
            latency_ms=reply.latency_ms,
            success=reply.success,
            error=reply.error,
        )
        return Response(
            {
                "conversation_id": conversation.id,
                "opening": reply.content,
                "provider": reply.provider,
                "model": reply.model,
                "latency_ms": reply.latency_ms,
            },
            status=status.HTTP_201_CREATED,
        )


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
        if conversation.feedback.get("reviewed"):
            record_call_mistakes(conversation)
        conversation.memory = tutor.remember(conversation)
        if conversation.memory:
            conversation.save(update_fields=("memory", "updated_at"))


def save_mira_line(conversation, tutor, mode, purpose, reply=None):
    reply = reply or tutor.reply(conversation, mode=mode)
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


def add_tutor_turn(conversation, message, tutor, defer_review=False):
    """Save the learner's turn and Mira's answer.

    The call has no fixed length. Each learner message is first checked for a wish to end
    the call ("it was nice talking, I have to go"); then Mira answers the goodbye and the
    review follows. Otherwise she simply replies and the conversation goes on.

    defer_review: return Mira's goodbye at once and leave the review to the finish endpoint,
    which the phone calls while she is still speaking.
    """
    started = perf_counter()
    ConversationTurn.objects.create(
        conversation=conversation,
        role=ConversationTurn.Role.USER,
        content=message,
    )
    turn_count = conversation.turns.filter(role=ConversationTurn.Role.USER).count()

    decision, chat_reply = tutor.respond(conversation, message)
    ModelRun.objects.create(
        conversation=conversation,
        purpose=ModelRun.Purpose.DECISION,
        provider=decision.provider,
        model=chat_model_for(conversation),
        latency_ms=decision.latency_ms,
        success=decision.success,
        error=decision.error,
    )
    if decision.end:
        reply = save_mira_line(conversation, tutor, "closing", ModelRun.Purpose.FAREWELL)
        if not defer_review:
            complete_conversation(conversation, tutor)
    else:
        reply = save_mira_line(
            conversation, tutor, "chat", ModelRun.Purpose.REPLY, reply=chat_reply
        )

    return {
        "conversation_id": conversation.id,
        "reply": reply.content,
        "provider": reply.provider,
        "model": reply.model,
        "latency_ms": reply.latency_ms,
        "turn_count": turn_count,
        "completed": decision.end,
        "feedback": conversation.feedback if conversation.completed_at else None,
        "score": conversation.score if conversation.completed_at else None,
        # Time the server spent on Mira's answer (and the review, at the end), for the call screen.
        "server_ms": int((perf_counter() - started) * 1000),
    }


def stream_tutor_turn(conversation, message, tutor):
    """add_tutor_turn in steps: each sentence of Mira as soon as it is written, then the result.

    The review is always left to the finish endpoint.
    """
    started = perf_counter()
    ConversationTurn.objects.create(
        conversation=conversation, role=ConversationTurn.Role.USER, content=message
    )
    turn_count = conversation.turns.filter(role=ConversationTurn.Role.USER).count()
    first_sentence_ms = None
    for item in tutor.respond_in_sentences(conversation, message):
        if isinstance(item, str):
            if first_sentence_ms is None:
                first_sentence_ms = int((perf_counter() - started) * 1000)
            yield {"type": "sentence", "text": item}
            continue
        decision, chat_reply = item
        ModelRun.objects.create(
            conversation=conversation,
            purpose=ModelRun.Purpose.DECISION,
            provider=decision.provider,
            model=chat_model_for(conversation),
            latency_ms=decision.latency_ms,
            success=decision.success,
            error=decision.error,
        )
        if decision.end:
            reply = save_mira_line(conversation, tutor, "closing", ModelRun.Purpose.FAREWELL)
            first_sentence_ms = int((perf_counter() - started) * 1000)
            for sentence in split_sentences(reply.content, last=True)[0]:
                yield {"type": "sentence", "text": sentence}
        else:
            reply = save_mira_line(
                conversation, tutor, "chat", ModelRun.Purpose.REPLY, reply=chat_reply
            )
        yield {
            "type": "done",
            "conversation_id": conversation.id,
            "reply": reply.content,
            "provider": reply.provider,
            "model": reply.model,
            "latency_ms": reply.latency_ms,
            "turn_count": turn_count,
            "completed": decision.end,
            "feedback": None,
            "score": None,
            "first_sentence_ms": first_sentence_ms,
            "server_ms": int((perf_counter() - started) * 1000),
        }


def json_lines(request, events):
    """A response that sends each event as one line of JSON, at the moment it is ready.

    The events are made in a worker thread, because the server may only wait for them
    without blocking its other requests.
    """
    lines: queue.Queue[bytes | None] = queue.Queue()

    def produce():
        try:
            for event in events():
                lines.put(json.dumps(event).encode() + b"\n")
        except Exception as exc:  # the phone must learn that the turn failed
            lines.put(json.dumps({"type": "error", "detail": str(exc)}).encode() + b"\n")
            raise
        finally:
            lines.put(None)

    threading.Thread(
        target=copy_context().run, args=(in_worker_thread, produce), daemon=True
    ).start()

    async def from_server_loop():
        while (line := await asyncio.to_thread(lines.get)) is not None:
            yield line

    is_async = isinstance(getattr(request, "_request", request), ASGIRequest)
    response = StreamingHttpResponse(
        from_server_loop() if is_async else iter(lines.get, None),
        content_type="application/x-ndjson",
        status=status.HTTP_201_CREATED,
    )
    response["Cache-Control"] = "no-cache"
    return response


class TutorMessageView(LearnersProviderMixin, APIView):
    tutor = Tutor()

    @extend_schema(
        summary="Send the learner's line as text and get Mira's reply",
        description=(
            'With "stream": true the answer is JSON lines: {"type": "sentence", "text": …} '
            'for each sentence of Mira as soon as it is written, then {"type": "done", …} '
            "with the fields of the normal answer."
        ),
        request=TutorMessageSerializer,
        responses={201: TurnResponseSerializer, 409: DetailSerializer},
    )
    def post(self, request):
        serializer = TutorMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        conversation = get_or_create_conversation(request.user, data)
        if conversation.completed_at:
            return Response(
                {"detail": "This conversation is already complete."},
                status=status.HTTP_409_CONFLICT,
            )
        if data["stream"]:
            return json_lines(
                request, lambda: stream_tutor_turn(conversation, data["message"], self.tutor)
            )
        result = add_tutor_turn(
            conversation, data["message"], self.tutor, defer_review=data["defer_review"]
        )
        return Response(result, status=status.HTTP_201_CREATED)


class TutorTranscribeView(APIView):
    """Voice to text only, so the phone can show each step of a turn and how long it took."""

    transcriber = WhisperTranscriber()

    @extend_schema(
        summary="Turn a recorded answer into text",
        request={"multipart/form-data": TutorTranscribeSerializer},
        responses={200: TranscriptSerializer, 422: DetailSerializer, 503: DetailSerializer},
    )
    def post(self, request):
        serializer = TutorTranscribeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        started = perf_counter()
        try:
            transcript = self.transcriber.transcribe(
                serializer.validated_data["audio"], serializer.validated_data["language"]
            )
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 422:
                # Whisper heard no words (silence or noise): not a fault, the phone just listens again.
                return Response(
                    {"detail": "No speech heard.", "code": "no_speech"},
                    status=status.HTTP_422_UNPROCESSABLE_ENTITY,
                )
            return Response(
                {"detail": f"Speech transcription failed: {exc}"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            return Response(
                {"detail": f"Speech transcription failed: {exc}"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(
            {"transcript": transcript, "server_ms": int((perf_counter() - started) * 1000)}
        )


class TutorVoiceView(LearnersProviderMixin, APIView):
    tutor = Tutor()
    transcriber = WhisperTranscriber()

    @extend_schema(
        summary="Send a recorded answer and get Mira's reply",
        request={"multipart/form-data": TutorVoiceSerializer},
        responses={
            201: VoiceTurnResponseSerializer,
            409: DetailSerializer,
            503: DetailSerializer,
        },
    )
    def post(self, request):
        serializer = TutorVoiceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        conversation = get_or_create_conversation(request.user, data)
        if conversation.completed_at:
            return Response(
                {"detail": "This conversation is already complete."},
                status=status.HTTP_409_CONFLICT,
            )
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


class TutorFinishView(LearnersProviderMixin, APIView):
    """End a call early and return the review the learner sees after hanging up."""

    tutor = Tutor()

    @extend_schema(
        summary="End a call and get its review", request=None, responses={200: ReviewSerializer}
    )
    def post(self, request, conversation_id):
        conversation = get_object_or_404(Conversation, id=conversation_id, user=request.user)
        complete_conversation(conversation, self.tutor)
        return Response(review_payload(conversation))


class TurnTimingView(APIView):
    """The phone reports how long each step of a spoken turn took."""

    @extend_schema(
        summary="Save how long one spoken turn took",
        request=TurnTimingSerializer,
        responses={201: TurnTimingSerializer},
    )
    def post(self, request, conversation_id):
        conversation = get_object_or_404(Conversation, id=conversation_id, user=request.user)
        serializer = TurnTimingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(conversation=conversation)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class QuickCorrectionsView(APIView):
    """First corrections from the grammar checker, shown while the AI writes the review."""

    @extend_schema(
        summary="Quick grammar corrections of a call",
        responses={200: QuickCorrectionsSerializer},
    )
    def get(self, request, conversation_id):
        conversation = get_object_or_404(Conversation, id=conversation_id, user=request.user)
        lines = list(
            conversation.turns.filter(role=ConversationTurn.Role.USER)
            .order_by("created_at", "id")
            .values_list("content", flat=True)
        )
        found = quick_corrections(conversation.language, lines)
        return Response({"corrections": list(found.values())})


class AiUsageView(LearnersProviderMixin, APIView):
    """Today's online AI requests (all learners of this PC share the key) and the daily limit."""

    @extend_schema(
        summary="Today's LLM requests and the daily limit", responses={200: AiUsageSerializer}
    )
    def get(self, request):
        from .chat_models import provider, uses_openrouter
        from .models import AiUsage

        if not uses_openrouter():
            return Response(
                {"provider": provider(), "requests": None, "rate_limited": 0, "daily_limit": None}
            )
        usage = AiUsage.objects.filter(day=timezone.localdate(), provider="openrouter").first()
        free = openrouter_free_tier()
        limit = None if free is None else FREE_TIER_DAILY if free else PAID_TIER_DAILY
        return Response(
            {
                "provider": "openrouter",
                "requests": usage.requests if usage else 0,
                "rate_limited": usage.rate_limited if usage else 0,
                "free_tier": free,
                "daily_limit": limit,
            }
        )


class AiStatusView(LearnersProviderMixin, APIView):
    """What Settings shows about Mira's AI: provider, model in use, last answer, requests."""

    @extend_schema(summary="Mira's AI: provider, model and usage", responses=AiStatusSerializer)
    def get(self, request):
        return Response(AiStatusSerializer(ai_status(request.user)).data)


class AiCheckView(LearnersProviderMixin, APIView):
    """Ask the AI one short question now; with OpenRouter, find a free model that answers."""

    @extend_schema(
        summary="Check Mira's AI now and pick a working free model",
        request=None,
        responses={200: AiStatusSerializer},
    )
    def post(self, request):
        return Response(AiStatusSerializer(check_ai(request.user)).data)


RECENT_CALLS = 30


class TutorCallListView(APIView):
    """Recent finished calls in one language, newest first, for the video call menu."""

    @extend_schema(
        operation_id="api_tutor_conversations_list",
        summary="Recent finished calls",
        parameters=[LANGUAGE_PARAMETER],
        responses={200: CallListSerializer},
    )
    def get(self, request):
        language = get_language(request.query_params.get("language")).code
        calls = Conversation.objects.filter(
            user=request.user, language=language, completed_at__isnull=False
        ).order_by("-completed_at")[:RECENT_CALLS]
        items = []
        for call in calls:
            learner_lines = list(
                call.turns.filter(role=ConversationTurn.Role.USER)
                .order_by("created_at", "id")
                .values_list("content", flat=True)
            )
            feedback = call.feedback or {}
            items.append(
                {
                    "id": call.id,
                    "language": call.language,
                    "completed_at": call.completed_at,
                    # A short title in the practice language, written with the review; older calls
                    # fall back to the first thing the learner said.
                    "title": feedback.get("title") or (learner_lines[0] if learner_lines else ""),
                    "replies": len(learner_lines),
                    "mistakes": sum(
                        len(c.get("mistakes") or [c]) for c in feedback.get("corrections") or []
                    ),
                    "reviewed": bool(feedback.get("reviewed")),
                    "result": (call.score or {}).get("label", ""),
                }
            )
        return Response({"calls": items})


class TutorConversationView(APIView):
    """Reopen the review of a finished call from the progress dashboard."""

    @extend_schema(summary="The review of a finished call", responses={200: ReviewSerializer})
    def get(self, request, conversation_id):
        conversation = get_object_or_404(
            Conversation, id=conversation_id, user=request.user, completed_at__isnull=False
        )
        return Response(review_payload(conversation))


class TutorModelsView(LearnersProviderMixin, APIView):
    """Models Mira may chat with (local Ollama ones that fit, or configured OpenRouter ids)."""

    @extend_schema(summary="Models Mira can chat with", responses={200: ChatModelsSerializer})
    def get(self, request):
        return Response(
            {
                "provider": provider(),
                "default": default_chat_model(),
                "review_model": review_model(),
                "models": chat_models(),
            }
        )


class TutorMemoryView(APIView):
    """GET: what Mira will be briefed with before the next call. DELETE: forget the call notes."""

    @extend_schema(
        summary="What Mira remembers about the learner",
        parameters=[LANGUAGE_PARAMETER],
        responses={200: MemorySerializer},
    )
    def get(self, request):
        language = get_language(request.query_params.get("language"))
        return Response(
            {
                "notes": [
                    {
                        "conversation_id": call.id,
                        "language": call.language,
                        "completed_at": call.completed_at,
                        "memory": call.memory,
                    }
                    for call in recent_notes(request.user)
                ],
                "weak_points": [
                    {"id": mistake.id, "original": mistake.original, "better": mistake.better}
                    for mistake in weak_points(request.user, language.code)
                ],
            }
        )

    @extend_schema(
        summary="Forget the notes of earlier calls", responses={200: ForgottenSerializer}
    )
    def delete(self, request):
        forgotten = (
            Conversation.objects.filter(user=request.user).exclude(memory="").update(memory="")
        )
        return Response({"forgotten": forgotten})


class TutorSpeechView(APIView):
    """Speak a line in Mira's voice for the chosen language (WAV audio)."""

    synthesizer = SpeechSynthesizer()

    @extend_schema(
        summary="Speak a line in Mira's voice",
        parameters=[TutorSpeechSerializer],
        responses={(200, "audio/wav"): OpenApiTypes.BINARY, 503: DetailSerializer},
    )
    def get(self, request):
        serializer = TutorSpeechSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            audio = self.synthesizer.synthesize(data["text"], data["language"], data["speed"])
        except httpx.HTTPError as exc:
            return Response(
                {"detail": f"Speech synthesis failed: {exc}"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        response = HttpResponse(audio, content_type="audio/wav")
        response["Cache-Control"] = "private, max-age=3600"
        return response
