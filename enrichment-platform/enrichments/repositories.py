from uuid import UUID

from flights.models import Flight

from .models import Enrichment


class EnrichmentRepository:
    def create(self, flight: Flight) -> Enrichment:
        return Enrichment.objects.create(flight=flight)

    def get(self, identifier: UUID) -> Enrichment | None:
        return (
            Enrichment.objects.select_related("flight")
            .prefetch_related("flight__legs")
            .filter(pk=identifier)
            .first()
        )

    def lock(self, identifier: UUID) -> Enrichment | None:
        return (
            Enrichment.objects.select_related("flight")
            .select_for_update(of=("self",))
            .filter(pk=identifier)
            .first()
        )

    def save(self, enrichment: Enrichment) -> None:
        enrichment.save()
