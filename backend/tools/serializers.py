from rest_framework import serializers


class ToolSummarySerializer(serializers.Serializer):
    key = serializers.CharField()
    label = serializers.CharField()
    version_label = serializers.CharField()
    description = serializers.CharField()
    documentation_url = serializers.URLField()
    function_count = serializers.IntegerField()
    categories = serializers.ListField(child=serializers.CharField())


class FunctionSummarySerializer(serializers.Serializer):
    key = serializers.CharField()
    tool_key = serializers.CharField()
    tool_label = serializers.CharField()
    label = serializers.CharField()
    category = serializers.CharField()
    description = serializers.CharField()
    supports_multiple_outputs = serializers.BooleanField()
