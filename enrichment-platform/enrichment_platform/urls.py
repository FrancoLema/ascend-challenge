"""URL configuration for the Enrichment Platform."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/internal/", include("enrichments.urls")),
]
