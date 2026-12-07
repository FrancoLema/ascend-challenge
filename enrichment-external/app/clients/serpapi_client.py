"""Google Flights booking options for a specific ordered itinerary."""

import json
import os
from typing import Any

import httpx


class SerpAPIError(Exception):
    """A safe-to-display provider integration error."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class SerpAPINetworkError(SerpAPIError):
    pass


class SerpAPIServerError(SerpAPIError):
    pass


class SerpAPIAuthenticationError(SerpAPIError):
    pass


class SerpAPIRequestError(SerpAPIError):
    pass


class SerpAPIResponseError(SerpAPIError):
    pass


class SerpAPIClient:
    URL = "https://serpapi.com/search"
    TIMEOUT_SECONDS = 30.0
    TRAVEL_CLASSES = {"Economy": 1, "Premium Economy": 2, "Business": 3, "First": 4}

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = (
            api_key if api_key is not None else os.getenv("SERPAPI_API_KEY", "")
        )
        if not self._api_key:
            raise SerpAPIAuthenticationError("SerpAPI API key is not configured")

    def get_booking_options(
        self, legs: list[dict[str, Any]], travel_class: str
    ) -> dict[str, Any]:
        """Fetch provider data; each leg uses the public flight contract's field names."""
        if travel_class not in self.TRAVEL_CLASSES or not legs:
            raise SerpAPIRequestError("Invalid itinerary or travel class")
        try:
            segments = [
                {
                    "flight_number": "".join(leg["flight_number"].split()).upper(),
                    "departure_id": leg["origin"],
                    "arrival_id": leg["destination"],
                    "date": leg["departure_time"][:10],
                }
                for leg in legs
            ]
        except (KeyError, TypeError, AttributeError):
            raise SerpAPIRequestError("Invalid itinerary fields") from None

        params = {
            "engine": "google_flights",
            "type": 2,
            "travel_class": self.TRAVEL_CLASSES[travel_class],
            "currency": "USD",
            "adults": 1,
            "selected_flights_json": json.dumps({"outbound": segments}),
            "no_cache": "true",
            "api_key": self._api_key,
        }
        try:
            response = httpx.get(self.URL, params=params, timeout=self.TIMEOUT_SECONDS)
        except httpx.RequestError:
            raise SerpAPINetworkError("SerpAPI network request failed") from None

        if response.status_code in (400, 404):
            raise SerpAPIRequestError(
                "SerpAPI rejected the request", status_code=response.status_code
            )
        if response.status_code in (500, 503):
            raise SerpAPIServerError(
                "SerpAPI server error", status_code=response.status_code
            )
        if response.status_code != 200:
            raise SerpAPIResponseError(
                "Unexpected SerpAPI HTTP status", status_code=response.status_code
            )

        try:
            payload = response.json()
        except ValueError:
            raise SerpAPIResponseError("SerpAPI returned invalid JSON") from None
        if not isinstance(payload, dict):
            raise SerpAPIResponseError("SerpAPI returned an invalid response")
        metadata = payload.get("search_metadata")
        if not isinstance(metadata, dict) or metadata.get("status") != "Success":
            raise SerpAPIResponseError("SerpAPI search did not complete successfully")
        if "error" in payload:
            raise SerpAPIResponseError(
                "SerpAPI returned a search error or ambiguous empty result"
            )
        return payload
