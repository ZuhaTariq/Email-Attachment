from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),

    path(
        "download/<int:pk>/",
        views.download,
        name="download",
    ),

    path(
        "preview/<int:pk>/",
        views.preview,
        name="preview",
    ),
]