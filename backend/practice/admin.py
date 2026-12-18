from django.contrib import admin

from .models import Mistake, PracticeAttempt


@admin.register(Mistake)
class MistakeAdmin(admin.ModelAdmin):
    list_display = (
        "original",
        "better",
        "language",
        "user",
        "times_practised",
        "times_correct",
        "created_at",
    )
    list_filter = ("language",)
    search_fields = ("original", "better", "user__email")


@admin.register(PracticeAttempt)
class PracticeAttemptAdmin(admin.ModelAdmin):
    list_display = ("user", "language", "kind", "source", "is_correct", "created_at")
    list_filter = ("language", "kind", "source", "is_correct")
    readonly_fields = [field.name for field in PracticeAttempt._meta.fields]
