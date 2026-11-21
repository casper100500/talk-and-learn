from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import LessonViewSet, health


router = DefaultRouter()
router.register("lessons", LessonViewSet, basename="lesson")

urlpatterns = [
    path("health/", health, name="health"),
    path("", include(router.urls)),
]

