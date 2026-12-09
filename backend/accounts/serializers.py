from django.contrib.auth import authenticate, password_validation
from rest_framework import serializers

from .models import User


# First names that mean "not asked yet" (the development session's placeholder).
UNNAMED = ("", "Learner")


class UserSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    needs_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "name", "needs_name", "levels", "native_language")

    def get_needs_name(self, obj):
        return obj.first_name.strip() in UNNAMED

    def get_name(self, obj):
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

