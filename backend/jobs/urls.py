from django.urls import path

from .views import (
    DirectUploadView,
    JobBundleDownloadView,
    JobDetailView,
    JobListCreateView,
    JobOutputDownloadView,
    UploadChunkView,
    UploadCompleteView,
    UploadDetailView,
    UploadInitView,
    UploadListView,
)

urlpatterns = [
    path("uploads/", UploadListView.as_view(), name="upload_list"),
    path("uploads/direct/", DirectUploadView.as_view(), name="upload_direct"),
    path("uploads/init/", UploadInitView.as_view(), name="upload_init"),
    path("uploads/<uuid:upload_id>/chunk/", UploadChunkView.as_view(), name="upload_chunk"),
    path("uploads/<uuid:upload_id>/complete/", UploadCompleteView.as_view(), name="upload_complete"),
    path("uploads/<uuid:pk>/", UploadDetailView.as_view(), name="upload_detail"),
    path("jobs/", JobListCreateView.as_view(), name="job_list_create"),
    path("jobs/<uuid:pk>/", JobDetailView.as_view(), name="job_detail"),
    path("jobs/<uuid:job_id>/download-all/", JobBundleDownloadView.as_view(), name="job_bundle_download"),
    path("jobs/<uuid:job_id>/outputs/<uuid:output_id>/download/", JobOutputDownloadView.as_view(), name="job_output_download"),
]
