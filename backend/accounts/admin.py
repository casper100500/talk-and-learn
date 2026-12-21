from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User

# One tick per AI: which ones this learner may choose in the app.
AI_TICKS = ("may_use_openrouter", "may_use_openai", "may_use_ollama")


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    ordering = ("email",)
    list_display = ("email", "first_name", *AI_TICKS, "is_active")
    list_editable = AI_TICKS
    search_fields = ("email", "first_name", "last_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal information", {"fields": ("first_name", "last_name")}),
        ("Mira", {"fields": ("ai_provider", *AI_TICKS, "correct_during_call")}),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "password1", "password2", "is_staff", "is_active"),
            },
        ),
    )
