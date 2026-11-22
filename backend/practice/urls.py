from django.urls import path

from .views import MistakeView, PracticeAttemptView, PracticeSessionView

urlpatterns = [
    path("session/", PracticeSessionView.as_view(), name="practice-session"),
    path("attempts/", PracticeAttemptView.as_view(), name="practice-attempts"),
    path("mistakes/<int:mistake_id>/", MistakeView.as_view(), name="practice-mistake"),
]
