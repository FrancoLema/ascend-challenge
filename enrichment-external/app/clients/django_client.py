"""Client for managing enrichments through Django's internal API."""

import os
from typing import Any
import httpx


class DjangoClientError(Exception):
    """A safe-to-display Django integration error."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class DjangoConfigurationError(DjangoClientError):
    pass


class DjangoNetworkError(DjangoClientError):
    pass


class DjangoHTTPError(DjangoClientError):
    pass


class DjangoResponseError(DjangoClientError):
    pass


class DjangoClient:
    TIMEOUT_SECONDS = 30.0

    def __init__(self, base_url: str | None = None, token: str | None = None) -> None:
        self._base_url = (
            base_url if base_url is not None else os.getenv("DJANGO_BASE_URL", "")
        )
        self._token = (
            token if token is not None else os.getenv("INTERNAL_SERVICE_TOKEN", "")
        )
        if not self._base_url or not self._token:
            raise DjangoConfigurationError(
                "Django base URL and service token are required"
            )

    def create_enrichment(self, offer: dict[str, Any]) -> dict[str, Any]:
        try:
            response = httpx.post(
                f"{self._base_url.rstrip('/')}/api/v1/internal/enrichments/",
                json={"offer": offer},
                headers={"Authorization": f"Bearer {self._token}"},
                timeout=self.TIMEOUT_SECONDS,
            )
        except httpx.RequestError:
            raise DjangoNetworkError(
                "Django request failed; creation outcome may be unknown"
            ) from None

        if response.status_code != 201:
            messages = {
                400: "Django rejected the flight data",
                401: "Django authentication failed",
                500: "Django server error",
                503: "Django persistence is unavailable",
            }
            raise DjangoHTTPError(
                messages.get(response.status_code, "Unexpected Django HTTP status"),
                status_code=response.status_code,
            )

        try:
            payload = response.json()
        except ValueError:
            raise DjangoResponseError(
                "Django returned an invalid creation response"
            ) from None
        if (
            not isinstance(payload, dict)
            or not payload.get("id")
            or payload.get("status") != "pending"
        ):
            raise DjangoResponseError("Django returned an invalid creation response")
        return payload

    def update_enrichment(
        self, enrichment_id: str, update: dict[str, Any]
    ) -> dict[str, Any]:
        try:
            response = httpx.patch(
                f"{self._base_url.rstrip('/')}/api/v1/internal/enrichments/{enrichment_id}/",
                json=update,
                headers={"Authorization": f"Bearer {self._token}"},
                timeout=self.TIMEOUT_SECONDS,
            )
        except httpx.RequestError:
            raise DjangoNetworkError(
                "Django request failed; update outcome may be unknown"
            ) from None

        if response.status_code != 200:
            raise DjangoHTTPError(
                "Django enrichment update failed", status_code=response.status_code
            )
        try:
            payload = response.json()
        except ValueError:
            raise DjangoResponseError(
                "Django returned an invalid update response"
            ) from None
        if (
            not isinstance(payload, dict)
            or payload.get("id") != enrichment_id
            or payload.get("status") != update["status"]
        ):
            raise DjangoResponseError("Django returned an invalid update response")
        return payload
