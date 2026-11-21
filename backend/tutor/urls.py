from django.urls import path

from .views import TutorMessageView


urlpatterns = [
    path("messages/", TutorMessageView.as_view(), name="tutor-message"),
]

