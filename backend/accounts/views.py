import secrets

from django.contrib.auth import get_user_model
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AI_PROVIDERS, LEVELS, NATIVE_LANGUAGES
from .serializers import (
    AuthResponseSerializer,
    DeviceSessionSerializer,
    LoginSerializer,
    MeUpdateSerializer,
    RegisterSerializer,
    UserSerializer,
)


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="Create an account with email and password",
        request=RegisterSerializer,
        responses={201: AuthResponseSerializer},
    )
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token = Token.objects.create(user=user)
        return Response(
            {"token": token.key, "user": UserSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="Sign in with email and password",
        request=LoginSerializer,
        responses={200: AuthResponseSerializer},
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "user": UserSerializer(user).data})


class LogoutView(APIView):
    @extend_schema(summary="Sign out: delete the token", request=None, responses={204: None})
    def post(self, request):
        request.auth.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    @extend_schema(summary="The signed-in learner", responses={200: UserSerializer})
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    @extend_schema(
        summary="Change the learner's settings",
        request=MeUpdateSerializer,
        responses={200: UserSerializer},
    )
    def patch(self, request):
        """Settings: name, level per practice language, quiz language, Mira's AI, corrections."""
        user, data, fields = request.user, request.data, []
        if "first_name" in data:
            name = str(data.get("first_name") or "").strip()[:NAME_MAX]
            if not name:
                return Response(
                    {"first_name": ["Enter your name."]}, status=status.HTTP_400_BAD_REQUEST
                )
            user.first_name = name
            fields.append("first_name")
        if "levels" in data:
            levels = data.get("levels")
            if not isinstance(levels, dict) or any(
                value not in LEVELS for value in levels.values()
            ):
                return Response(
                    {"levels": [f"Use one of {', '.join(LEVELS)}."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.levels = {**user.levels, **{str(k)[:5]: v for k, v in levels.items()}}
            fields.append("levels")
        if "native_language" in data:
            if data.get("native_language") not in NATIVE_LANGUAGES:
                return Response(
                    {"native_language": ["Unknown language."]}, status=status.HTTP_400_BAD_REQUEST
                )
            user.native_language = data["native_language"]
            fields.append("native_language")
        if "ai_provider" in data:
            name = data.get("ai_provider")
            if name not in AI_PROVIDERS or not user.may_use(name):
                return Response(
                    {"ai_provider": ["You cannot choose this AI."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.ai_provider = name
            fields.append("ai_provider")
        if "correct_during_call" in data:
            if not isinstance(data["correct_during_call"], bool):
                return Response(
                    {"correct_during_call": ["Use true or false."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.correct_during_call = data["correct_during_call"]
            fields.append("correct_during_call")
        if fields:
            user.save(update_fields=fields)
        return Response(UserSerializer(user).data)


NAME_MAX = 40


class DeviceSessionView(APIView):
    """Sign-up without registration: a new phone gives only a name and gets its own account.

    The token returned is the phone's private key: the app stores it securely and signs in
    with it from then on, so the same phone always opens the same learner's data.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="Create an account for a new phone",
        request=DeviceSessionSerializer,
        responses={201: AuthResponseSerializer},
    )
    def post(self, request):
        name = str(request.data.get("name") or "").strip()[:NAME_MAX]
        if not name:
            return Response({"name": ["Enter your name."]}, status=status.HTTP_400_BAD_REQUEST)
        user = get_user_model().objects.create_user(
            f"phone-{secrets.token_hex(8)}@talk-and-learn.test", None, first_name=name
        )
        token = Token.objects.create(user=user)
        return Response(
            {"token": token.key, "user": UserSerializer(user).data}, status=status.HTTP_201_CREATED
        )
