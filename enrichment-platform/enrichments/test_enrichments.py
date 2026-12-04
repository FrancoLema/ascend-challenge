from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.urls import reverse

from flights.models import Flight
from .admin import EnrichmentAdmin
from .models import Enrichment


@pytest.fixture
def flight(db):
    return Flight.objects.create(
        upstream_id="offer-1",
        travel_class="Business",
        last_seen=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )


@pytest.mark.django_db
def test_multiple_enrichments_and_protected_flight(flight):
    first = Enrichment.objects.create(flight=flight)

    second = Enrichment.objects.create(
        flight=flight,
        status="completed",
        price=Decimal("2500.50"),
        currency="USD",
        observed_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
    )
    second.refresh_from_db()

    assert first.id != second.id
    assert first.price is None
    assert second.price == Decimal("2500.50")
    assert flight.enrichments.count() == 2


@pytest.mark.django_db
def test_flight_with_enrichment_is_protected(flight):
    Enrichment.objects.create(flight=flight)

    with pytest.raises(ProtectedError):
        flight.delete()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "values",
    [
        {"status": "invalid"},
        {"attempt_count": -1},
        {
            "status": "completed",
            "price": Decimal("-1"),
            "currency": "USD",
            "observed_at": datetime(2026, 1, 2, tzinfo=timezone.utc),
        },
        {"status": "completed"},
        {"price": Decimal("1")},
        {"status": "failed"},
        {"error_code": "unexpected", "error_message": "unexpected"},
    ],
)
def test_database_rejects_invalid_records(flight, values):
    with pytest.raises(IntegrityError), transaction.atomic():
        Enrichment.objects.create(flight=flight, **values)


@pytest.mark.django_db
def test_admin_read_only_and_search(client, flight):
    enrichment = Enrichment.objects.create(flight=flight)
    user = get_user_model().objects.create_superuser(username="staff", password="test")
    client.force_login(user)
    detail = reverse("admin:enrichments_enrichment_change", args=[enrichment.pk])
    url = reverse("admin:enrichments_enrichment_changelist")

    detail_response = client.get(detail)
    change_response = client.post(detail, {})
    add_response = client.get(reverse("admin:enrichments_enrichment_add"))
    delete_response = client.post(
        reverse("admin:enrichments_enrichment_delete", args=[enrichment.pk]), {}
    )
    by_flight = client.get(url, {"q": flight.upstream_id})
    by_id = client.get(url, {"q": str(enrichment.id)})
    missing = client.get(url, {"q": str(uuid4())})

    assert detail_response.status_code == 200
    assert change_response.status_code == 403
    assert add_response.status_code == 403
    assert delete_response.status_code == 403
    assert str(enrichment.id).encode() in by_flight.content
    assert str(enrichment.id).encode() in by_id.content
    assert str(enrichment.id).encode() not in missing.content


@pytest.mark.django_db
def test_admin_queryset_fetches_flight_in_one_query(rf, flight):
    Enrichment.objects.create(flight=flight)
    Enrichment.objects.create(flight=flight)
    model_admin = EnrichmentAdmin(Enrichment, admin.site)
    request = rf.get("/")

    with CaptureQueriesContext(connection) as queries:
        records = list(
            model_admin.get_queryset(request).select_related(
                *model_admin.list_select_related
            )
        )
        flight_ids = [record.flight.upstream_id for record in records]

    assert flight_ids == ["offer-1", "offer-1"]
    assert len(queries) == 1
