from django.urls import path
from .views import EnrichmentCollectionView, EnrichmentDetailView

urlpatterns = [
    path(
        "enrichments/",
        EnrichmentCollectionView.as_view(),
        name="internal-enrichment-create",
    ),
    path(
        "enrichments/<str:identifier>/",
        EnrichmentDetailView.as_view(),
        name="internal-enrichment-detail",
    ),
]
