import asyncio
import json
import logging
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, call

import pytest
import httpx

from app.clients.django_client import DjangoNetworkError
from app.clients.serpapi_client import SerpAPINetworkError
from app.main import app
from app.services.enrichment_service import EnrichmentService, ProviderDataError


@pytest.fixture
def provider():
    data = json.loads(
        (Path(__file__).parent / "fixtures/serpapi_success.json").read_text()
    )
    # The captured response has a four-hour connection, now outside the limit.
    data["selected_flights"][0]["flights"][0]["arrival_airport"][
        "time"
    ] = "2027-03-13 07:05"
    return data


@pytest.fixture
def offer():
    legs = [
        {
            "origin": "JFK",
            "destination": "CAI",
            "departure_time": "2027-03-12 12:45",
            "arrival_time": "2027-03-13 06:05",
            "flight_number": "MS986",
            "aircraft_type": "Airbus",
            "cabin_type": "Business",
            "duration": 620,
            "layover_time": "245.0",
            "distance": 5614,
        },
        {
            "origin": "CAI",
            "destination": "ATH",
            "departure_time": "2027-03-13 10:10",
            "arrival_time": "2027-03-13 12:15",
            "flight_number": "MS747",
            "aircraft_type": "Airbus",
            "cabin_type": "Business",
            "duration": 125,
            "layover_time": "0.0",
            "distance": 688,
        },
    ]
    return {
        "id": "flight-1",
        "travel_class": "Business",
        "origin": "JFK",
        "destination": "ATH",
        "departure_time": legs[0]["departure_time"],
        "arrival_time": legs[-1]["arrival_time"],
        "flight_numbers": ["MS986", "MS747"],
        "legs": legs,
        "last_seen": "2026-11-24T03:38:05Z",
    }


@pytest.fixture
def clients(provider):
    django = Mock()
    django.create_enrichment.return_value = {"id": "test-id", "status": "pending"}
    serp = Mock()
    serp.get_booking_options.return_value = provider
    return django, serp


def test_success_and_lowest_price(offer, clients):
    django, serp = clients
    result = EnrichmentService(django, serp).enrich(offer)
    assert result == {
        "id": "test-id",
        "outcome": "completed",
        "price": "3532",
        "currency": "USD",
    }
    django.create_enrichment.assert_called_once_with(offer)
    serp.get_booking_options.assert_called_once_with(offer["legs"], "Business")

    processing, completed = django.update_enrichment.call_args_list
    assert processing == call(
        "test-id",
        {"status": "processing", "attempt_count": 1, "result": None, "error": None},
    )
    assert completed.args[0] == "test-id"
    update = completed.args[1]
    assert update["status"] == "completed"
    assert update["attempt_count"] == 1
    assert update["result"]["price"] == "3532"
    assert update["result"]["currency"] == "USD"
    assert datetime.fromisoformat(
        update["result"]["observed_at"]
    ).utcoffset() == timedelta(0)
    assert update["error"] is None


def test_success_logs_flow_without_payload(offer, clients, caplog):
    offer["id"] = "private-offer-marker"
    with caplog.at_level(logging.DEBUG, logger="app"):
        EnrichmentService(*clients).enrich(offer)

    for message in (
        "Creating enrichment in Django",
        "Django enrichment created",
        "Requesting SerpAPI booking options",
        "SerpAPI response received",
        "Itinerary matched and connections validated",
        "Lowest valid price selected",
    ):
        assert message in caplog.text
    assert "enrichment_id=test-id" in caplog.text
    assert "private-offer-marker" not in caplog.text


def test_provider_failure_log_does_not_expose_error_details(offer, clients, caplog):
    clients[1].get_booking_options.side_effect = SerpAPINetworkError("secret-marker")
    with caplog.at_level(logging.DEBUG, logger="app"):
        with pytest.raises(SerpAPINetworkError):
            EnrichmentService(*clients).enrich(offer)

    assert "Provider processing failed" in caplog.text
    assert "SerpAPINetworkError" in caplog.text
    assert "secret-marker" not in caplog.text


def test_normalization(offer, clients):
    offer["legs"][0]["flight_number"] = " mS 986 "
    clients[1].get_booking_options.return_value["selected_flights"][0]["flights"][0][
        "travel_class"
    ] = "  BUSINESS   class "
    assert EnrichmentService(*clients).enrich(offer)["price"] == "3532"


@pytest.mark.parametrize(
    "minutes,success", [(-61, False), (-60, True), (60, True), (61, False)]
)
def test_schedule_tolerance(offer, clients, minutes, success):
    flight = clients[1].get_booking_options.return_value["selected_flights"][0][
        "flights"
    ][0]
    flight["departure_airport"]["time"] = (
        datetime(2027, 3, 12, 12, 45) + timedelta(minutes=minutes)
    ).strftime("%Y-%m-%d %H:%M")
    if success:
        assert EnrichmentService(*clients).enrich(offer)["outcome"] == "completed"
    else:
        assert EnrichmentService(*clients).enrich(offer)["outcome"] == "no_valid_flight"


@pytest.mark.parametrize(
    "minutes,success", [(29, False), (30, True), (120, True), (180, True), (181, False)]
)
def test_connection_boundaries(offer, clients, minutes, success):
    flight = clients[1].get_booking_options.return_value["selected_flights"][0][
        "flights"
    ][1]
    departure = datetime(2027, 3, 13, 7, 5) + timedelta(minutes=minutes)
    flight["departure_airport"]["time"] = departure.strftime("%Y-%m-%d %H:%M")
    offer["legs"][1]["departure_time"] = flight["departure_airport"]["time"]
    if success:
        assert EnrichmentService(*clients).enrich(offer)["outcome"] == "completed"
    else:
        assert EnrichmentService(*clients).enrich(offer)["outcome"] == "no_valid_flight"


def test_original_provider_response_exceeds_connection_limit(offer, clients):
    provider = json.loads(
        (Path(__file__).parent / "fixtures/serpapi_success.json").read_text()
    )
    clients[1].get_booking_options.return_value = provider
    assert EnrichmentService(*clients).enrich(offer) == {
        "id": "test-id",
        "outcome": "no_valid_flight",
        "message": "No se encontraron vuelos válidos para la solicitud.",
    }
    update = clients[0].update_enrichment.call_args.args
    assert update[0] == "test-id"
    assert update[1]["status"] == "not_found"
    assert update[1]["error"]["code"] == "no_matching_price"
    assert update[1]["result"] is None


def test_connection_crosses_midnight(offer, clients):
    flights = clients[1].get_booking_options.return_value["selected_flights"][0][
        "flights"
    ]
    flights[0]["arrival_airport"]["time"] = "2027-03-13 23:45"
    flights[1]["departure_airport"]["time"] = "2027-03-14 00:15"
    offer["legs"][0]["arrival_time"] = "2027-03-13 23:45"
    offer["legs"][1]["departure_time"] = "2027-03-14 00:15"
    assert EnrichmentService(*clients).enrich(offer)["outcome"] == "completed"


@pytest.mark.parametrize(
    "change",
    [
        "airport",
        "flight",
        "cabin",
        "currency",
        "empty",
        "missing",
        "malformed",
        "prices",
    ],
)
def test_invalid_provider_data(offer, clients, change):
    data = clients[1].get_booking_options.return_value
    flight = data["selected_flights"][0]["flights"][0]
    if change == "airport":
        flight["departure_airport"]["id"] = "LAX"
    if change == "flight":
        flight["flight_number"] = "XX1"
    if change == "cabin":
        flight["travel_class"] = "Economy"
    if change == "currency":
        data["search_parameters"]["currency"] = "EUR"
    if change == "empty":
        data["selected_flights"] = []
    if change == "missing":
        del flight["arrival_airport"]
    if change == "malformed":
        data["booking_options"] = [None]
    if change == "prices":
        data["booking_options"] = [
            {"together": {"price": x}}
            for x in (0, -1, float("nan"), float("inf"), True, "1")
        ]
    if change in {"airport", "flight", "cabin"}:
        assert EnrichmentService(*clients).enrich(offer)["outcome"] == "no_valid_flight"
    else:
        with pytest.raises(ProviderDataError) as exc:
            EnrichmentService(*clients).enrich(offer)
        assert exc.value.enrichment_id == "test-id"


def test_invalid_prices_are_skipped(offer, clients):
    data = clients[1].get_booking_options.return_value
    data["booking_options"] += [{"together": {"price": 0}}, {"together": {"price": -5}}]
    assert EnrichmentService(*clients).enrich(offer)["price"] == "3532"


def test_django_failure_prevents_provider_call(offer, clients):
    clients[0].create_enrichment.side_effect = DjangoNetworkError("unavailable")
    with pytest.raises(DjangoNetworkError):
        EnrichmentService(*clients).enrich(offer)
    clients[1].get_booking_options.assert_not_called()


def test_provider_failure_keeps_enrichment_id(offer, clients):
    clients[1].get_booking_options.side_effect = SerpAPINetworkError("unavailable")
    with pytest.raises(SerpAPINetworkError) as exc:
        EnrichmentService(*clients).enrich(offer)
    assert exc.value.enrichment_id == "test-id"
    update = clients[0].update_enrichment.call_args.args
    assert update[0] == "test-id"
    assert update[1]["status"] == "failed"
    assert update[1]["error"]["code"] == "provider_error"


def test_processing_update_failure_prevents_provider_call(offer, clients):
    clients[0].update_enrichment.side_effect = DjangoNetworkError("unavailable")
    with pytest.raises(DjangoNetworkError):
        EnrichmentService(*clients).enrich(offer)
    clients[1].get_booking_options.assert_not_called()


@pytest.mark.parametrize("outcome", ["completed", "not_found", "failed"])
def test_terminal_update_failure_is_propagated(offer, clients, outcome):
    clients[0].update_enrichment.side_effect = [None, DjangoNetworkError("unavailable")]
    if outcome == "not_found":
        clients[1].get_booking_options.return_value["selected_flights"][0]["flights"][
            0
        ]["flight_number"] = "XX1"
    elif outcome == "failed":
        clients[1].get_booking_options.side_effect = SerpAPINetworkError("unavailable")
    with pytest.raises(DjangoNetworkError):
        EnrichmentService(*clients).enrich(offer)


def test_terminal_update_finishes_before_response(offer, clients):
    events = []
    clients[0].update_enrichment.side_effect = lambda identifier, update: events.append(
        update["status"]
    )
    result = EnrichmentService(*clients).enrich(offer)
    events.append("response")
    assert events == ["processing", "completed", "response"]
    assert result["outcome"] == "completed"


def test_endpoint_update_failure_returns_503(monkeypatch, offer, clients):
    monkeypatch.setattr("app.api.DjangoClient", lambda: clients[0])
    monkeypatch.setattr("app.api.SerpAPIClient", lambda: clients[1])
    clients[0].update_enrichment.side_effect = [None, DjangoNetworkError("unavailable")]
    response = post_offer(offer)
    assert response.status_code == 503


def test_endpoint(monkeypatch, offer, clients):
    monkeypatch.setattr("app.api.DjangoClient", lambda: clients[0])
    monkeypatch.setattr("app.api.SerpAPIClient", lambda: clients[1])
    response = post_offer(offer)
    assert response.status_code == 200
    assert response.json()["price"] == "3532"


def test_endpoint_reports_invalid_connection(monkeypatch, offer, clients):
    monkeypatch.setattr("app.api.DjangoClient", lambda: clients[0])
    monkeypatch.setattr("app.api.SerpAPIClient", lambda: clients[1])
    clients[1].get_booking_options.return_value = json.loads(
        (Path(__file__).parent / "fixtures/serpapi_success.json").read_text()
    )
    response = post_offer(offer)
    assert response.status_code == 200
    assert response.json() == {
        "id": "test-id",
        "outcome": "no_valid_flight",
        "message": "No se encontraron vuelos válidos para la solicitud.",
    }


def test_httpx_request_log_does_not_expose_api_key(caplog):
    transport = httpx.MockTransport(lambda request: httpx.Response(200))
    with caplog.at_level(logging.INFO):
        with httpx.Client(transport=transport) as client:
            client.get(
                "https://example.test/search", params={"api_key": "secret-marker"}
            )
    assert "secret-marker" not in caplog.text


def test_endpoint_rejects_invalid_offer(offer):
    invalid = deepcopy(offer)
    invalid["legs"][0]["origin"] = "invalid"
    response = post_offer(invalid)
    assert response.status_code == 422


def post_offer(offer):
    async def request():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.post("/api/v1/enrichments", json=offer)

    return asyncio.run(request())
