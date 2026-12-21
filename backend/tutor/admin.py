from django.contrib import admin

from .models import Conversation, ConversationTurn, ModelRun, PaidRequest, TurnTiming


class ConversationTurnInline(admin.TabularInline):
    model = ConversationTurn
    extra = 0
    readonly_fields = ("role", "content", "created_at")


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("user", "language", "lesson", "created_at", "completed_at", "updated_at")
    list_filter = ("language",)
    search_fields = ("user__email", "turns__content")
    inlines = (ConversationTurnInline,)


@admin.register(ModelRun)
class ModelRunAdmin(admin.ModelAdmin):
    list_display = ("provider", "model", "success", "latency_ms", "created_at")
    list_filter = ("provider", "success", "model")
    readonly_fields = (
        "conversation",
        "provider",
        "model",
        "latency_ms",
        "success",
        "error",
        "created_at",
    )


@admin.register(TurnTiming)
class TurnTimingAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "total_ms",
        "upload_ms",
        "whisper_ms",
        "first_sentence_ms",
        "reply_ms",
        "voice_ms",
        "streamed",
    )
    list_filter = ("streamed", "conversation__language")


@admin.register(PaidRequest)
class PaidRequestAdmin(admin.ModelAdmin):
    list_display = ("created_at", "model", "purpose", "input_tokens", "output_tokens", "cost")
    list_filter = ("purpose", "model")
