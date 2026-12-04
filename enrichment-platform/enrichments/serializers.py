from datetime import datetime
from rest_framework import serializers

from flights.serializers import AwareDateTimeField, OfferSerializer, StrictSerializer
from .models import STATUS_CHOICES


class CreateSerializer(StrictSerializer):
    offer = OfferSerializer()


class ResultSerializer(StrictSerializer):
    price = serializers.DecimalField(max_digits=20, decimal_places=2, min_value=0)
    currency = serializers.CharField(max_length=3, min_length=1)
    observed_at = AwareDateTimeField()


class ErrorSerializer(StrictSerializer):
    code = serializers.CharField()
    message = serializers.CharField()


class UpdateSerializer(StrictSerializer):
    status = serializers.ChoiceField(choices=STATUS_CHOICES)
    attempt_count = serializers.IntegerField(min_value=0, max_value=2147483647)
    result = ResultSerializer(allow_null=True)
    error = ErrorSerializer(allow_null=True)

    def validate(self, data):
        status = data["status"]
        if (status == "completed") != (data["result"] is not None):
            raise serializers.ValidationError(
                "A result is required only for completed status."
            )
        if (status in {"failed", "not_found"}) != (data["error"] is not None):
            raise serializers.ValidationError(
                "An error is required only for failed or not_found status."
            )
        if status == "not_found" and data["error"]["code"] != "no_matching_price":
            raise serializers.ValidationError(
                "not_found requires the no_matching_price error code."
            )
        return data


def status_data(item):
    return {
        "id": str(item.pk),
        "flight_id": item.flight.upstream_id,
        "status": item.status,
        "created_at": item.created_at.isoformat(),
        "started_at": item.started_at.isoformat() if item.started_at else None,
        "completed_at": item.completed_at.isoformat() if item.completed_at else None,
        "attempt_count": item.attempt_count,
        "result": (
            {
                "price": str(item.price),
                "currency": item.currency,
                "observed_at": item.observed_at.isoformat(),
            }
            if item.price is not None
            else None
        ),
        "error": (
            {"code": item.error_code, "message": item.error_message}
            if item.error_code
            else None
        ),
    }


def offer_data(flight):
    legs = list(flight.legs.all())

    def schedule(day, clock):
        return datetime.combine(day, clock).strftime("%Y-%m-%d %H:%M:%S")

    return {
        "id": flight.upstream_id,
        "travel_class": flight.travel_class,
        "origin": legs[0].origin,
        "destination": legs[-1].destination,
        "departure_time": schedule(legs[0].departure_date, legs[0].departure_time),
        "arrival_time": schedule(legs[-1].arrival_date, legs[-1].arrival_time),
        "flight_numbers": [leg.flight_number for leg in legs],
        "legs": [
            {
                "origin": leg.origin,
                "destination": leg.destination,
                "departure_time": schedule(leg.departure_date, leg.departure_time),
                "arrival_time": schedule(leg.arrival_date, leg.arrival_time),
                "flight_number": leg.flight_number,
                "aircraft_type": leg.aircraft_type,
                "cabin_type": leg.cabin_type,
                "duration": leg.duration,
                "layover_time": str(leg.layover_time),
                "distance": leg.distance,
            }
            for leg in legs
        ],
        "last_seen": flight.last_seen.isoformat(),
    }
