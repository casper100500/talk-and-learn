from django.contrib import admin
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from tutor.progress import ProgressView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(permission_classes=[]), name="schema"),
    path(
        "swagger/",
        SpectacularSwaggerView.as_view(url_name="schema", permission_classes=[]),
        name="swagger-ui",
    ),
    path("api/auth/", include("accounts.urls")),
    path("api/progress/", ProgressView.as_view(), name="progress"),
    path("api/practice/", include("practice.urls")),
    path("api/", include("learning.urls")),
    path("api/tutor/", include("tutor.urls")),
]

# In development the app server also serves the static files of the admin and Swagger pages.
urlpatterns += staticfiles_urlpatterns()
