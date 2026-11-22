from django.contrib import admin
from django.urls import include, path

from tutor.progress import ProgressView


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/progress/", ProgressView.as_view(), name="progress"),
    path("api/practice/", include("practice.urls")),
    path("api/", include("learning.urls")),
    path("api/tutor/", include("tutor.urls")),
]

