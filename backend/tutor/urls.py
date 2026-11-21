from django.urls import path

from .views import TutorFinishView, TutorMessageView, TutorVoiceView


urlpatterns = [
    path("messages/", TutorMessageView.as_view(), name="tutor-message"),
    path("voice/", TutorVoiceView.as_view(), name="tutor-voice"),
    path("conversations/<int:conversation_id>/finish/", TutorFinishView.as_view(), name="tutor-finish"),
]
