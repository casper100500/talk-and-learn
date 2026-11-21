from rest_framework import serializers


class TutorMessageSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=4000, trim_whitespace=True)
    conversation_id = serializers.IntegerField(required=False)
    lesson_id = serializers.IntegerField(required=False)


class TutorVoiceSerializer(serializers.Serializer):
    audio = serializers.FileField()
    conversation_id = serializers.IntegerField(required=False)
    lesson_id = serializers.IntegerField(required=False)

