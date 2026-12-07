import logging

from fastapi import APIRouter, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.clients.django_client import DjangoClient, DjangoClientError
from app.clients.serpapi_client import SerpAPIClient, SerpAPIError
from app.schemas import Offer
from app.services.enrichment_service import EnrichmentService

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


async def validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    logger.warning("Enrichment request validation failed")
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "invalid_request", "message": "Invalid request."}},
    )


@router.post("/api/v1/enrichments", response_model=None)
def enrich(offer: Offer) -> dict | JSONResponse:
    logger.info("Validated enrichment request received")
    try:
        service = EnrichmentService(DjangoClient(), SerpAPIClient())
        return service.enrich(offer.model_dump())
    except DjangoClientError:
        logger.error("Django enrichment persistence failed")
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "django_unavailable",
                    "message": "Enrichment persistence failed; its outcome may be unknown.",
                }
            },
        )
    except SerpAPIError as exc:
        logger.error(
            "Enrichment provider request or validation failed: enrichment_id=%s error_type=%s",
            getattr(exc, "enrichment_id", None),
            type(exc).__name__,
        )
        error = {
            "code": "provider_error",
            "message": "The pricing provider could not validate the itinerary.",
        }
        if getattr(exc, "enrichment_id", None):
            error["enrichment_id"] = exc.enrichment_id
        return JSONResponse(status_code=502, content={"error": error})
