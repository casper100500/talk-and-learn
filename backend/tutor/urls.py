from django.urls import path

from .views import (
    AiCheckView,
    AiStatusView,
    AiUsageView,
    QuickCorrectionsView,
    TurnTimingView,
    TutorCallListView,
    TutorCallStartView,
    TutorConversationView,
    TutorFinishView,
    TutorMemoryView,
    TutorMessageView,
    TutorModelsView,
    TutorSpeechView,
    TutorTranscribeView,
    TutorVoiceView,
)

urlpatterns = [
    path("models/", TutorModelsView.as_view(), name="tutor-models"),
    path("memory/", TutorMemoryView.as_view(), name="tutor-memory"),
    path("calls/start/", TutorCallStartView.as_view(), name="tutor-call-start"),
    path("messages/", TutorMessageView.as_view(), name="tutor-message"),
    path("voice/", TutorVoiceView.as_view(), name="tutor-voice"),
    path("transcribe/", TutorTranscribeView.as_view(), name="tutor-transcribe"),
    path("speech/", TutorSpeechView.as_view(), name="tutor-speech"),
    path("usage/", AiUsageView.as_view(), name="ai-usage"),
    path("ai/", AiStatusView.as_view(), name="ai-status"),
    path("ai/check/", AiCheckView.as_view(), name="ai-check"),
    path("conversations/", TutorCallListView.as_view(), name="tutor-calls"),
    path(
        "conversations/<int:conversation_id>/",
        TutorConversationView.as_view(),
        name="tutor-conversation",
    ),
    path(
        "conversations/<int:conversation_id>/timings/",
        TurnTimingView.as_view(),
        name="tutor-turn-timing",
    ),
    path(
        "conversations/<int:conversation_id>/quick-corrections/",
        QuickCorrectionsView.as_view(),
        name="tutor-quick-corrections",
    ),
    path(
        "conversations/<int:conversation_id>/finish/",
        TutorFinishView.as_view(),
        name="tutor-finish",
    ),
]
