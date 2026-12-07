import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from app.clients.django_client import DjangoClient
from app.clients.serpapi_client import SerpAPIClient, SerpAPIError

SCHEDULE_TOLERANCE = timedelta(minutes=60)
MIN_CONNECTION_TIME = timedelta(minutes=30)
MAX_CONNECTION_TIME = timedelta(minutes=180)
logger = logging.getLogger(__name__)


class ProviderDataError(SerpAPIError):
    """The provider response cannot establish a valid priced itinerary."""


class NoValidFlight(Exception):
    """A well-formed itinerary does not satisfy the requested constraints."""


class EnrichmentService:
    def __init__(
        self, django_client: DjangoClient, serpapi_client: SerpAPIClient
    ) -> None:
        self.django_client = django_client
        self.serpapi_client = serpapi_client

    def enrich(self, offer: dict[str, Any]) -> dict[str, Any]:
        logger.info("Creating enrichment in Django")
        created = self.django_client.create_enrichment(offer)
        enrichment_id = created["id"]
        logger.info("Django enrichment created: enrichment_id=%s", enrichment_id)
        self.django_client.update_enrichment(
            enrichment_id,
            {"status": "processing", "attempt_count": 1, "result": None, "error": None},
        )
        try:
            logger.info(
                "Requesting SerpAPI booking options: enrichment_id=%s", enrichment_id
            )
            response = self.serpapi_client.get_booking_options(
                offer["legs"], offer["travel_class"]
            )
            observed_at = datetime.now(timezone.utc).isoformat()
            logger.debug("SerpAPI response received: enrichment_id=%s", enrichment_id)
            self._validate_itinerary(offer["legs"], response)
            logger.info(
                "Itinerary matched and connections validated: enrichment_id=%s",
                enrichment_id,
            )
            price = self._lowest_price(response, "USD")
            logger.info(
                "Lowest valid price selected: enrichment_id=%s currency=USD",
                enrichment_id,
            )
        except NoValidFlight:
            logger.info("No valid flight found: enrichment_id=%s", enrichment_id)
            self.django_client.update_enrichment(
                enrichment_id,
                {
                    "status": "not_found",
                    "attempt_count": 1,
                    "result": None,
                    "error": {
                        "code": "no_matching_price",
                        "message": "No valid flight found for the requested itinerary.",
                    },
                },
            )
            return {
                "id": enrichment_id,
                "outcome": "no_valid_flight",
                "message": "No se encontraron vuelos válidos para la solicitud.",
            }
        except SerpAPIError as exc:
            logger.warning(
                "Provider processing failed: enrichment_id=%s error_type=%s",
                enrichment_id,
                type(exc).__name__,
            )
            self.django_client.update_enrichment(
                enrichment_id,
                {
                    "status": "failed",
                    "attempt_count": 1,
                    "result": None,
                    "error": {
                        "code": "provider_error",
                        "message": "The pricing provider could not validate the itinerary.",
                    },
                },
            )
            exc.enrichment_id = enrichment_id
            raise
        self.django_client.update_enrichment(
            enrichment_id,
            {
                "status": "completed",
                "attempt_count": 1,
                "result": {
                    "price": str(price),
                    "currency": "USD",
                    "observed_at": observed_at,
                },
                "error": None,
            },
        )
        return {
            "id": created["id"],
            "outcome": "completed",
            "price": str(price),
            "currency": "USD",
        }

    def _normalize_number(self, value: str) -> str:
        return "".join(value.split()).upper()

    def _normalize_cabin(self, value: str) -> str:
        return " ".join(value.casefold().split()).removesuffix(" class")

    def _provider_schedule(self, value: Any) -> datetime:
        if not isinstance(value, str):
            raise ValueError("Invalid schedule")
        parsed = (
            datetime.strptime(value, "%Y-%m-%d %H:%M")
            if len(value) == 16
            else datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        )
        return parsed

    def _validate_itinerary(
        self, legs: list[dict[str, Any]], payload: dict[str, Any]
    ) -> None:
        """Compare each requested schedule with the corresponding provider schedule.

        Each departure and arrival may differ by up to 60 minutes in either
        direction. Connections between consecutive flights are checked separately.
        """
        try:
            selected = payload["selected_flights"]
            if not isinstance(selected, list) or len(selected) != 1:
                raise ValueError("Ambiguous selected flights")
            flights = selected[0]["flights"]
            if not isinstance(flights, list):
                raise ValueError("Invalid segments")
            if len(flights) != len(legs):
                raise NoValidFlight("Incorrect segment count")
            previous_arrival = None
            for requested, flight in zip(legs, flights):
                departure = flight["departure_airport"]
                arrival = flight["arrival_airport"]
                departure_time = self._provider_schedule(departure["time"])
                arrival_time = self._provider_schedule(arrival["time"])
                if any(
                    not isinstance(value, str) or not value.strip()
                    for value in (
                        departure["id"],
                        arrival["id"],
                        flight["flight_number"],
                        flight["travel_class"],
                    )
                ):
                    raise ValueError("Invalid itinerary fields")
                if (
                    departure["id"] != requested["origin"]
                    or arrival["id"] != requested["destination"]
                    or self._normalize_number(flight["flight_number"])
                    != self._normalize_number(requested["flight_number"])
                    or self._normalize_cabin(flight["travel_class"])
                    != self._normalize_cabin(requested["cabin_type"])
                ):
                    raise NoValidFlight("Itinerary mismatch")
                if any(
                    abs(actual - datetime.fromisoformat(expected)) > SCHEDULE_TOLERANCE
                    for actual, expected in (
                        (departure_time, requested["departure_time"]),
                        (arrival_time, requested["arrival_time"]),
                    )
                ):
                    raise NoValidFlight("Schedule mismatch")
                if previous_arrival is not None:
                    self._validate_connection_time(previous_arrival, departure_time)
                previous_arrival = arrival_time
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            raise ProviderDataError(
                "SerpAPI returned an invalid or mismatched itinerary"
            ) from None

    def _validate_connection_time(
        self, previous_arrival: datetime, departure_time: datetime
    ) -> None:
        """Require 30–180 minutes between consecutive provider flight segments.

        This connection time is distinct from the requested-to-provider schedule
        tolerance and uses full local dates and times.
        """
        connection_time = departure_time - previous_arrival
        logger.debug(
            "Validating connection duration: minutes=%s",
            connection_time.total_seconds() / 60,
        )
        if not MIN_CONNECTION_TIME <= connection_time <= MAX_CONNECTION_TIME:
            raise NoValidFlight("Invalid connection")

    def _lowest_price(self, payload: dict[str, Any], currency: str) -> Decimal:
        try:
            if payload["search_parameters"]["currency"] != currency:
                raise ValueError("Currency mismatch")
            options = payload["booking_options"]
            if not isinstance(options, list) or not options:
                raise ValueError("Missing booking options")
            prices = []
            for option in options:
                value = option.get("together", {}).get("price")
                if isinstance(value, bool) or not isinstance(
                    value, (int, float, Decimal)
                ):
                    continue
                try:
                    price = Decimal(str(value))
                    if price.is_finite() and price > 0:
                        prices.append(price)
                except InvalidOperation:
                    continue
            if not prices:
                raise ValueError("No valid price")
            return min(prices)
        except (KeyError, TypeError, ValueError, AttributeError):
            raise ProviderDataError(
                "SerpAPI returned invalid pricing or currency"
            ) from None
