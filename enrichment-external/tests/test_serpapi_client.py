import json

import httpx
import pytest

from app.clients.serpapi_client import (
    SerpAPIAuthenticationError,
    SerpAPIClient,
    SerpAPINetworkError,
    SerpAPIRequestError,
    SerpAPIResponseError,
    SerpAPIServerError,
)


@pytest.fixture
def legs():
    return [
        {
            "flight_number": "ms 986",
            "origin": "JFK",
            "destination": "CAI",
            "departure_time": "2027-03-12 12:45:00",
        },
        {
            "flight_number": "MS747",
            "origin": "CAI",
            "destination": "ATH",
            "departure_time": "2027-03-13 10:10:00",
        },
    ]


@pytest.fixture
def result():
    return {
        "search_metadata": {"status": "Success"},
        "selected_flights": [
            {"flights": [{"flight_number": "MS 986"}, {"flight_number": "MS 747"}]}
        ],
        "booking_options": [{"together": {"price": 1234}}],
    }


@pytest.mark.parametrize(
    "cabin,value",
    [("Economy", 1), ("Premium Economy", 2), ("Business", 3), ("First", 4)],
)
def test_request_and_response(monkeypatch, legs, result, cabin, value):
    calls = []

    def get(url, *, params, timeout):
        calls.append((url, params, timeout))
        return httpx.Response(200, json=result)

    monkeypatch.setattr(httpx, "get", get)
    monkeypatch.setenv("SERPAPI_API_KEY", "test-secret")
    response = SerpAPIClient().get_booking_options(legs, cabin)

    url, params, timeout = calls[0]
    assert url == "https://serpapi.com/search"
    assert timeout > 0
    assert {
        key: params[key]
        for key in (
            "engine",
            "type",
            "travel_class",
            "currency",
            "adults",
            "no_cache",
            "api_key",
        )
    } == {
        "engine": "google_flights",
        "type": 2,
        "travel_class": value,
        "currency": "USD",
        "adults": 1,
        "no_cache": "true",
        "api_key": "test-secret",
    }
    assert json.loads(params["selected_flights_json"]) == {
        "outbound": [
            {
                "flight_number": "MS986",
                "departure_id": "JFK",
                "arrival_id": "CAI",
                "date": "2027-03-12",
            },
            {
                "flight_number": "MS747",
                "departure_id": "CAI",
                "arrival_id": "ATH",
                "date": "2027-03-13",
            },
        ]
    }
    assert response == result


@pytest.mark.parametrize(
    "status,error",
    [
        (400, SerpAPIRequestError),
        (404, SerpAPIRequestError),
        (500, SerpAPIServerError),
        (503, SerpAPIServerError),
        (201, SerpAPIResponseError),
        (401, SerpAPIResponseError),
        (429, SerpAPIResponseError),
        (302, SerpAPIResponseError),
    ],
)
def test_http_errors_are_safe(monkeypatch, legs, status, error):
    monkeypatch.setattr(
        httpx,
        "get",
        lambda *args, **kwargs: httpx.Response(
            status, json={"error": "test-secret"}, headers={"Retry-After": "30"}
        ),
    )

    with pytest.raises(error) as exc:
        SerpAPIClient("test-secret").get_booking_options(legs, "Business")

    assert exc.value.status_code == status
    assert "test-secret" not in str(exc.value)


@pytest.mark.parametrize(
    "error", [httpx.ConnectError("test-secret"), httpx.ReadTimeout("test-secret")]
)
def test_network_errors_are_safe(monkeypatch, legs, error):
    def get(*args, **kwargs):
        raise error

    monkeypatch.setattr(httpx, "get", get)
    with pytest.raises(SerpAPINetworkError) as exc:
        SerpAPIClient("test-secret").get_booking_options(legs, "Business")

    assert "test-secret" not in str(exc.value)
    assert exc.value.__suppress_context__


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"search_metadata": {"status": "Error"}, "error": "failure"},
        {"search_metadata": {"status": "Success"}, "error": "no results"},
    ],
)
def test_ambiguous_or_invalid_responses_fail(monkeypatch, legs, payload):
    monkeypatch.setattr(
        httpx, "get", lambda *args, **kwargs: httpx.Response(200, json=payload)
    )

    with pytest.raises(SerpAPIResponseError):
        SerpAPIClient("test-secret").get_booking_options(legs, "Business")


def test_success_preserves_incomplete_booking_data(monkeypatch, legs):
    payload = {"search_metadata": {"status": "Success"}, "booking_options": []}
    monkeypatch.setattr(
        httpx, "get", lambda *args, **kwargs: httpx.Response(200, json=payload)
    )

    response = SerpAPIClient("test-secret").get_booking_options(legs, "Business")

    assert response == payload


def test_invalid_json(monkeypatch, legs):
    monkeypatch.setattr(
        httpx, "get", lambda *args, **kwargs: httpx.Response(200, text="not json")
    )

    with pytest.raises(SerpAPIResponseError):
        SerpAPIClient("test-secret").get_booking_options(legs, "Business")


def test_missing_key_and_invalid_input(monkeypatch, legs):
    monkeypatch.delenv("SERPAPI_API_KEY", raising=False)

    with pytest.raises(SerpAPIAuthenticationError):
        SerpAPIClient()
    with pytest.raises(SerpAPIRequestError):
        SerpAPIClient("key").get_booking_options(legs, "Unknown")
    with pytest.raises(SerpAPIRequestError):
        SerpAPIClient("key").get_booking_options([{}], "Business")
