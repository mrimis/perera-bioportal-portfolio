from django.urls import path

from .views import FunctionDetailView, ToolDetailView, ToolListView

urlpatterns = [
    path("", ToolListView.as_view(), name="tool_list"),
    path("<str:tool_key>/", ToolDetailView.as_view(), name="tool_detail"),
    path("<str:tool_key>/functions/<str:function_key>/", FunctionDetailView.as_view(), name="function_detail"),
]
