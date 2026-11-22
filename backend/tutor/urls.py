from django.urls import path

from .views import TutorConversationView, TutorFinishView, TutorMessageView, TutorSpeechView, TutorVoiceView


urlpatterns = [
    path("messages/", TutorMessageView.as_view(), name="tutor-message"),
    path("voice/", TutorVoiceView.as_view(), name="tutor-voice"),
    path("speech/", TutorSpeechView.as_view(), name="tutor-speech"),
    path("conversations/<int:conversation_id>/", TutorConversationView.as_view(), name="tutor-conversation"),
    path("conversations/<int:conversation_id>/finish/", TutorFinishView.as_view(), name="tutor-finish"),
]
