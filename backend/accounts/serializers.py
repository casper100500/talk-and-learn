from django.contrib.auth import authenticate, password_validation
from rest_framework import serializers

from .models import AI_PROVIDERS, LEVELS, NATIVE_LANGUAGES, User

# First names that mean "not asked yet" (the development session's placeholder).
UNNAMED = ("", "Learner")


class UserSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    needs_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "name",
            "needs_name",
            "levels",
            "native_language",
            "ai_provider",
            "correct_during_call",
        )

    def get_needs_name(self, obj) -> bool:
        return obj.first_name.strip() in UNNAMED

    def get_name(self, obj) -> str:
        return obj.first_name or obj.email.split("@", 1)[0]


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    name = serializers.CharField(max_length=150, required=False, allow_blank=True)

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value

    def create(self, validated_data):
        name = validated_data.pop("name", "").strip()
        return User.objects.create_user(first_name=name, **validated_data)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            email=attrs["email"].lower(),
            password=attrs["password"],
        )
        if not user:
            raise serializers.ValidationError("Incorrect email or password.")
        if not user.is_active:
            raise serializers.ValidationError("This account is disabled.")
        attrs["user"] = user
        return attrs


# The serializers below describe request and response bodies for the API documentation.


class AuthResponseSerializer(serializers.Serializer):
    """The token to send as "Authorization: Token <key>", and the signed-in learner."""

    token = serializers.CharField()
    user = UserSerializer()


class DeviceSessionSerializer(serializers.Serializer):
    name = serializers.CharField(help_text="The learner's first name (cut at 40 characters).")


class MeUpdateSerializer(serializers.Serializer):
    """Every field is optional; only the fields sent are changed."""

    first_name = serializers.CharField(required=False)
    levels = serializers.DictField(
        child=serializers.ChoiceField(choices=LEVELS),
        required=False,
        help_text='Level per practice language, for example {"fr": "beginner"}.',
    )
    native_language = serializers.ChoiceField(choices=list(NATIVE_LANGUAGES), required=False)
    ai_provider = serializers.ChoiceField(
        choices=AI_PROVIDERS, required=False, help_text="Who writes Mira's answers."
    )
    correct_during_call = serializers.BooleanField(
        required=False, help_text="False: Mira only talks; mistakes appear in the review."
    )
