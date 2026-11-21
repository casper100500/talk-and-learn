from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from learning.models import Lesson

from .models import Conversation, ConversationTurn, ModelRun
from .serializers import TutorMessageSerializer
from .services import OllamaTutor


class TutorMessageView(APIView):
    tutor = OllamaTutor()

    def post(self, request):
        serializer = TutorMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if conversation_id := data.get("conversation_id"):
            conversation = get_object_or_404(
                Conversation,
                id=conversation_id,
                user=request.user,
            )
        else:
            lesson = None
            if lesson_id := data.get("lesson_id"):
                lesson = get_object_or_404(Lesson, id=lesson_id, is_published=True)
            conversation = Conversation.objects.create(user=request.user, lesson=lesson)

        ConversationTurn.objects.create(
            conversation=conversation,
            role=ConversationTurn.Role.USER,
            content=data["message"],
        )
        reply = self.tutor.reply(conversation)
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
        return Response(
            {
                "conversation_id": conversation.id,
                "reply": reply.content,
                "provider": reply.provider,
                "model": reply.model,
                "latency_ms": reply.latency_ms,
            },
            status=status.HTTP_201_CREATED,
        )

