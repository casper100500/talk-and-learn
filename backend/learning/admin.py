from django.contrib import admin

from .models import Attempt, Exercise, Lesson


class ExerciseInline(admin.TabularInline):
    model = Exercise
    extra = 1


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "language", "order", "is_published")
    list_editable = ("order", "is_published")
    list_filter = ("language", "is_published")
    inlines = (ExerciseInline,)


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = ("user", "exercise", "is_correct", "created_at")
    list_filter = ("is_correct", "created_at")
    search_fields = ("user__email", "answer")
    readonly_fields = ("user", "exercise", "answer", "is_correct", "created_at")

