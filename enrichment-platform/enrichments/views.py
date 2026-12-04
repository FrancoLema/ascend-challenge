from uuid import UUID

from django.db import DatabaseError, IntegrityError
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import ServiceTokenAuthentication
from .repositories import EnrichmentRepository
from .serializers import CreateSerializer, UpdateSerializer, offer_data, status_data
from .services import Conflict, EnrichmentService, NotFound


def error(code, message, http_status, details=None):
    body = {"code": code, "message": message}
    if details is not None:
        body["details"] = details
    return Response({"error": body}, status=http_status)


class InternalAPIView(APIView):
    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = []

    def handle_exception(self, exc):
        if isinstance(exc, APIException):
            response = super().handle_exception(exc)
            code = "unauthorized" if response.status_code == 401 else "invalid_request"
            return error(
                code,
                (
                    "Authentication failed."
                    if code == "unauthorized"
                    else "Invalid request."
                ),
                response.status_code,
                None if code == "unauthorized" else response.data,
            )
        if isinstance(exc, IntegrityError):
            return error("conflict", "The request conflicts with stored data.", 409)
        if isinstance(exc, DatabaseError):
            return error("unavailable", "Persistence is unavailable.", 503)
        if isinstance(exc, Conflict):
            return error(
                "conflict",
                "The requested update conflicts with the current state.",
                409,
            )
        if isinstance(exc, NotFound):
            return error("not_found", "Enrichment not found.", 404)
        return error("internal_error", "An internal error occurred.", 500)


class EnrichmentCollectionView(InternalAPIView):
    def post(self, request):
        serializer = CreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = EnrichmentService().create(serializer.validated_data["offer"])
        return Response(
            {"id": str(item.pk), "status": item.status}, status=status.HTTP_201_CREATED
        )


class EnrichmentDetailView(InternalAPIView):
    def identifier(self, value):
        try:
            return UUID(value)
        except ValueError:
            raise NotFound()

    def get(self, request, identifier):
        item = EnrichmentRepository().get(self.identifier(identifier))
        if item is None:
            raise NotFound()
        data = status_data(item)
        data["offer"] = offer_data(item.flight)
        return Response(data)

    def patch(self, request, identifier):
        serializer = UpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = EnrichmentService().update(
            self.identifier(identifier), serializer.validated_data
        )
        return Response(status_data(item))
