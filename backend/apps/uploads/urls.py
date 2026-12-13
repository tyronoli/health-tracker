from django.urls import path

from . import views

urlpatterns = [
    path("uploads/", views.UploadCreateView.as_view(), name="upload-create"),
    path("uploads/<int:pk>/", views.UploadDetailView.as_view(), name="upload-detail"),
    path("uploads/<int:pk>/file/", views.UploadFileView.as_view(), name="upload-file"),
    path(
        "uploads/<int:pk>/download/",
        views.UploadDownloadView.as_view(),
        name="upload-download",
    ),
]
