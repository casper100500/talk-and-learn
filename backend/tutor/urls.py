from django.urls import path

from .views import TutorMessageView, TutorVoiceView


urlpatterns = [
    path("messages/", TutorMessageView.as_view(), name="tutor-message"),
    path("voice/", TutorVoiceView.as_view(), name="tutor-voice"),
]

