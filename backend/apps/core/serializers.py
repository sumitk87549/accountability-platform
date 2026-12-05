from rest_framework import serializers


class HealthSerializer(serializers.Serializer):
    status = serializers.CharField()
    code = serializers.CharField(required=False)
