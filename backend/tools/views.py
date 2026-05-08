from __future__ import annotations

from rest_framework.response import Response
from rest_framework.views import APIView

from .registry import registry


class ToolListView(APIView):
    def get(self, _request):
        return Response({"tools": registry.list_tools()})


class ToolDetailView(APIView):
    def get(self, _request, tool_key: str):
        try:
            tool = registry.get_tool(tool_key)
        except KeyError:
            return Response({"detail": "Unknown tool."}, status=404)
        payload = {
            **registry._summarize_tool(tool),
            "functions": registry.list_functions(tool_key),
        }
        return Response(payload)


class FunctionDetailView(APIView):
    def get(self, _request, tool_key: str, function_key: str):
        try:
            function = registry.get_function(tool_key, function_key)
        except KeyError:
            return Response({"detail": "Unknown tool function."}, status=404)
        return Response(function)
