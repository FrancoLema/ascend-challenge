from typing import Any
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from flights.repositories import FlightRepository
from .models import Enrichment
from .repositories import EnrichmentRepository


class Conflict(Exception):
    pass


class NotFound(Exception):
    pass


class EnrichmentService:
    def __init__(self) -> None:
        self.flights = FlightRepository()
        self.enrichments = EnrichmentRepository()

    @transaction.atomic
    def create(self, offer: dict[str, Any]) -> Enrichment:
        return self.enrichments.create(self.flights.save_offer(offer))

    def _matches_update(self, item: Enrichment, data: dict[str, Any]) -> bool:
        result = (
            {
                "price": item.price,
                "currency": item.currency,
                "observed_at": item.observed_at,
            }
            if item.price is not None
            else None
        )
        error = (
            {"code": item.error_code, "message": item.error_message}
            if item.error_code is not None
            else None
        )
        return (
            item.status == data["status"]
            and item.attempt_count == data["attempt_count"]
            and result == data["result"]
            and error == data["error"]
        )

    def _validate_update(self, item: Enrichment, data: dict[str, Any]) -> None:
        transitions = {
            "pending": {"processing", "failed"},
            "processing": {"completed", "not_found", "failed", "retrying"},
            "retrying": {"processing", "failed"},
        }
        if (
            data["status"] not in transitions.get(item.status, set())
            or data["attempt_count"] < item.attempt_count
        ):
            raise Conflict()
        if (
            data["status"] == "processing"
            and data["attempt_count"] != item.attempt_count + 1
        ):
            raise Conflict()
        if (
            data["status"] != "processing"
            and data["attempt_count"] != item.attempt_count
        ):
            raise Conflict()

    def _apply_update(self, item: Enrichment, data: dict[str, Any]) -> None:
        status = data["status"]
        result, error = data["result"], data["error"]
        now = timezone.now()
        if data["status"] == "processing" and item.started_at is None:
            item.started_at = now
        if data["status"] in {"completed", "not_found", "failed"}:
            item.completed_at = now
        item.status, item.attempt_count = status, data["attempt_count"]
        item.price = result["price"] if result else None
        item.currency = result["currency"] if result else None
        item.observed_at = result["observed_at"] if result else None
        item.error_code = error["code"] if error else None
        item.error_message = error["message"] if error else None

    @transaction.atomic
    def update(self, identifier: UUID, data: dict[str, Any]) -> Enrichment:
        item = self.enrichments.lock(identifier)
        if item is None:
            raise NotFound()
        if self._matches_update(item, data):
            return item
        self._validate_update(item, data)
        self._apply_update(item, data)
        self.enrichments.save(item)
        return item
