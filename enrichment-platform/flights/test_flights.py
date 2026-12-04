from datetime import date, datetime, time, timezone
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.urls import reverse

from .models import Flight, FlightLeg


@pytest.fixture
def flight(db):
    return Flight.objects.create(
        upstream_id="offer-1",
        travel_class="Business",
        last_seen=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )


def make_leg(flight, position, **overrides):
    values = dict(
        flight=flight,
        position=position,
        origin="JFK",
        destination="CAI",
        departure_date=date(2027, 3, 12),
        departure_time=time(12, 45),
        arrival_date=date(2027, 3, 13),
        arrival_time=time(6, 5),
        flight_number="MS986",
        aircraft_type="A350",
        cabin_type="Business",
        duration=620,
        layover_time=Decimal("245.0"),
        distance=5614,
    )
    values.update(overrides)
    return FlightLeg.objects.create(**values)


@pytest.mark.django_db
def test_persistence_order_and_constraints(flight):
    make_leg(flight, 1)
    leg = make_leg(flight, 0)

    positions = list(flight.legs.values_list("position", flat=True))
    leg.refresh_from_db()

    assert positions == [0, 1]
    assert (leg.departure_date, leg.departure_time, leg.layover_time) == (
        date(2027, 3, 12),
        time(12, 45),
        Decimal("245.0"),
    )


@pytest.mark.django_db
def test_duplicate_leg_position_is_rejected(flight):
    make_leg(flight, 0)

    with pytest.raises(IntegrityError), transaction.atomic():
        make_leg(flight, 0)


@pytest.mark.django_db
def test_negative_layover_is_rejected(flight):
    with pytest.raises(IntegrityError), transaction.atomic():
        make_leg(flight, 2, layover_time=Decimal("-1"))


@pytest.mark.django_db
def test_duplicate_upstream_id_is_rejected(flight):
    with pytest.raises(IntegrityError), transaction.atomic():
        Flight.objects.create(
            upstream_id=flight.upstream_id,
            travel_class="Business",
            last_seen=flight.last_seen,
        )


@pytest.mark.django_db
def test_deleting_flight_deletes_legs(flight):
    make_leg(flight, 0)

    flight.delete()

    assert not FlightLeg.objects.exists()


@pytest.mark.django_db
def test_admin_is_read_only_and_orders_inline(client, flight):
    make_leg(flight, 1, flight_number="SECOND")
    make_leg(flight, 0, flight_number="FIRST")
    user = get_user_model().objects.create_superuser(username="staff", password="test")
    client.force_login(user)

    response = client.get(reverse("admin:flights_flight_change", args=[flight.pk]))
    change = client.post(reverse("admin:flights_flight_change", args=[flight.pk]), {})
    add = client.get(reverse("admin:flights_flight_add"))
    delete = client.post(reverse("admin:flights_flight_delete", args=[flight.pk]), {})

    assert response.status_code == 200
    assert response.content.index(b"FIRST") < response.content.index(b"SECOND")
    assert change.status_code == 403
    assert add.status_code == 403
    assert delete.status_code == 403
