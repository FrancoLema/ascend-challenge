from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.urls import reverse

from flights.models import Flight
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
    assert client.get(detail).status_code == 200
    assert client.post(detail, {}).status_code == 403
    assert client.get(reverse("admin:enrichments_enrichment_add")).status_code == 403
    assert (
        client.post(
            reverse("admin:enrichments_enrichment_delete", args=[enrichment.pk]), {}
        ).status_code
        == 403
    )
    url = reverse("admin:enrichments_enrichment_changelist")
    assert (
        str(enrichment.id).encode()
        in client.get(url, {"q": flight.upstream_id}).content
    )
    assert (
        str(enrichment.id).encode()
        in client.get(url, {"q": str(enrichment.id)}).content
    )
    assert (
        str(enrichment.id).encode() not in client.get(url, {"q": str(uuid4())}).content
    )


@pytest.mark.django_db
def test_admin_queryset_fetches_flight_in_one_query(rf, flight):
    from django.contrib import admin
    from .admin import EnrichmentAdmin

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
        assert [record.flight.upstream_id for record in records] == [
            "offer-1",
            "offer-1",
        ]
    assert len(queries) == 1
