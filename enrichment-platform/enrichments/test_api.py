from copy import deepcopy
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from flights.models import Flight
from .models import Enrichment

OFFER = {
    "id": "offer-1",
    "travel_class": "Business",
    "origin": "JFK",
    "destination": "CAI",
    "departure_time": "2027-03-12 12:45",
    "arrival_time": "2027-03-13 06:05",
    "flight_numbers": ["MS986"],
    "legs": [
        {
            "origin": "JFK",
            "destination": "CAI",
            "departure_time": "2027-03-12 12:45:00",
            "arrival_time": "2027-03-13 06:05:00",
            "flight_number": "MS986",
            "aircraft_type": "A350",
            "cabin_type": "Business",
            "duration": 620,
            "layover_time": "0.0",
            "distance": 5614,
        }
    ],
    "last_seen": "2026-11-24T03:38:05Z",
}
URL = "/api/v1/internal/enrichments/"


@pytest.fixture
def client():
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer test-token")
    return client


@pytest.mark.django_db
@override_settings(INTERNAL_SERVICE_TOKEN="test-token")
def test_submission_repeated_offer_and_get(client):
    first = client.post(URL, {"offer": OFFER}, format="json")
    changed = deepcopy(OFFER)
    changed["legs"][0]["aircraft_type"] = "A320"

    second = client.post(URL, {"offer": changed}, format="json")
    response = client.get(URL + first.data["id"] + "/")

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.data["id"] != second.data["id"]
    assert Flight.objects.count() == 1
    assert Enrichment.objects.count() == 2
    assert response.status_code == 200
    assert response.data["offer"]["legs"][0]["aircraft_type"] == "A320"


@pytest.mark.django_db
@override_settings(INTERNAL_SERVICE_TOKEN="test-token")
def test_auth_validation_and_missing(client):
    invalid_offer = {**OFFER, "origin": "BAD!"}
    missing_url = URL + str(uuid4()) + "/"

    unauthorized = APIClient().post(URL, {}, format="json")
    invalid = client.post(URL, {"offer": invalid_offer}, format="json")
    missing = client.get(missing_url)
    malformed = client.get(URL + "bad-id/")

    assert unauthorized.status_code == 401
    assert invalid.status_code == 400
    assert missing.status_code == 404
    assert malformed.status_code == 404


@pytest.mark.django_db
@override_settings(INTERNAL_SERVICE_TOKEN="test-token")
def test_atomic_rollback(client):
    payload = {"offer": OFFER}

    with patch(
        "enrichments.repositories.EnrichmentRepository.create",
        side_effect=RuntimeError("failure"),
    ):
        response = client.post(URL, payload, format="json")

    assert response.status_code == 500
    assert "failure" not in str(response.data)
    assert not Flight.objects.exists()


@pytest.mark.django_db
@override_settings(INTERNAL_SERVICE_TOKEN="test-token")
def test_lifecycle_and_terminal_idempotency(client):
    item = client.post(URL, {"offer": OFFER}, format="json").data
    url = URL + item["id"] + "/"
    processing = {
        "status": "processing",
        "attempt_count": 1,
        "result": None,
        "error": None,
    }
    processing_response = client.patch(url, processing, format="json")
    completed = {
        "status": "completed",
        "attempt_count": 1,
        "result": {
            "price": "123.45",
            "currency": "USD",
            "observed_at": "2027-03-12T12:45:00Z",
        },
        "error": None,
    }
    first = client.patch(url, completed, format="json")

    again = client.patch(url, completed, format="json")
    conflicting = client.patch(
        url,
        {**completed, "result": {**completed["result"], "price": "99.00"}},
        format="json",
    )
    invalid_transition = client.patch(url, processing, format="json")
    unrelated = client.patch(url, {**completed, "flight_id": "other"}, format="json")

    assert processing_response.status_code == 200
    assert first.status_code == 200
    assert again.status_code == 200
    assert again.data["completed_at"] == first.data["completed_at"]
    assert conflicting.status_code == 409
    assert invalid_transition.status_code == 409
    assert unrelated.status_code == 400


@pytest.mark.django_db
@override_settings(INTERNAL_SERVICE_TOKEN="test-token")
def test_repeated_processing_and_failed_updates(client):
    item = client.post(URL, {"offer": OFFER}, format="json").data
    url = URL + item["id"] + "/"
    processing = {
        "status": "processing",
        "attempt_count": 1,
        "result": None,
        "error": None,
    }
    failed = {
        "status": "failed",
        "attempt_count": 1,
        "result": None,
        "error": {"code": "provider_error", "message": "Provider failed"},
    }

    first_processing = client.patch(url, processing, format="json")
    repeated_processing = client.patch(url, processing, format="json")
    first_failed = client.patch(url, failed, format="json")
    repeated_failed = client.patch(url, failed, format="json")
    conflicting = client.patch(
        url,
        {**failed, "error": {"code": "other", "message": "Provider failed"}},
        format="json",
    )

    assert first_processing.status_code == repeated_processing.status_code == 200
    assert repeated_processing.data["started_at"] == first_processing.data["started_at"]
    assert first_failed.status_code == repeated_failed.status_code == 200
    assert repeated_failed.data["completed_at"] == first_failed.data["completed_at"]
    assert conflicting.status_code == 409
