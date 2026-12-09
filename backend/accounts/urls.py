from django.urls import path

from .views import DevelopmentSessionView, DeviceSessionView, LoginView, LogoutView, MeView, RegisterView


urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", MeView.as_view(), name="me"),
    path("device/", DeviceSessionView.as_view(), name="device-session"),
    path("development-session/", DevelopmentSessionView.as_view(), name="development-session"),
]

