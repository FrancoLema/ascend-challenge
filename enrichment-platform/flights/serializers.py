import re
from datetime import datetime

from rest_framework import serializers


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, dict):
            unknown = set(data) - set(self.fields)
            if unknown:
                raise serializers.ValidationError(
                    {key: ["Unknown field."] for key in unknown}
                )
        return super().to_internal_value(data)


class LocalScheduleField(serializers.Field):
    def to_internal_value(self, value):
        if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}(?::\d{2})?", value
        ):
            raise serializers.ValidationError(
                "Expected a local date and time without an offset."
            )
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            raise serializers.ValidationError("Invalid date and time.")


class AwareDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        if not isinstance(value, str) or not re.search(
            r"(?:Z|[+-]\d{2}:\d{2})$", value
        ):
            raise serializers.ValidationError("An explicit UTC offset is required.")
        return super().to_internal_value(value)


class DecimalStringField(serializers.DecimalField):
    def to_internal_value(self, value):
        if not isinstance(value, str) or not re.fullmatch(r"\d+(?:\.\d+)?", value):
            raise serializers.ValidationError("Expected a nonnegative decimal string.")
        return super().to_internal_value(value)


class LegSerializer(StrictSerializer):
    origin = serializers.RegexField(r"^[A-Z]{3}$")
    destination = serializers.RegexField(r"^[A-Z]{3}$")
    departure_time = LocalScheduleField()
    arrival_time = LocalScheduleField()
    flight_number = serializers.CharField(trim_whitespace=False)
    aircraft_type = serializers.CharField(trim_whitespace=False)
    cabin_type = serializers.ChoiceField(
        choices=["Economy", "Premium Economy", "Business", "First"]
    )
    duration = serializers.IntegerField(min_value=0, max_value=9223372036854775807)
    layover_time = DecimalStringField(max_digits=20, decimal_places=6, min_value=0)
    distance = serializers.IntegerField(min_value=0, max_value=9223372036854775807)


class OfferSerializer(StrictSerializer):
    id = serializers.CharField(max_length=255, trim_whitespace=False)
    travel_class = serializers.ChoiceField(
        choices=["Economy", "Premium Economy", "Business", "First"]
    )
    origin = serializers.RegexField(r"^[A-Z]{3}$")
    destination = serializers.RegexField(r"^[A-Z]{3}$")
    departure_time = LocalScheduleField()
    arrival_time = LocalScheduleField()
    flight_numbers = serializers.ListField(
        child=serializers.CharField(trim_whitespace=False), allow_empty=False
    )
    legs = LegSerializer(many=True, allow_empty=False)
    last_seen = AwareDateTimeField()

    def validate(self, data):
        legs = data["legs"]
        if not data["id"].strip() or any(
            not leg["aircraft_type"].strip() for leg in legs
        ):
            raise serializers.ValidationError("Strings must not be blank.")
        if (
            data["origin"],
            data["departure_time"],
            data["destination"],
            data["arrival_time"],
        ) != (
            legs[0]["origin"],
            legs[0]["departure_time"],
            legs[-1]["destination"],
            legs[-1]["arrival_time"],
        ):
            raise serializers.ValidationError(
                "Itinerary endpoints and schedule must match the first and last legs."
            )
        normalize = lambda value: "".join(value.split()).upper()
        if [normalize(x) for x in data["flight_numbers"]] != [
            normalize(leg["flight_number"]) for leg in legs
        ]:
            raise serializers.ValidationError(
                "Flight numbers must match the ordered legs."
            )
        if any(
            not normalize(leg["flight_number"])
            or leg["cabin_type"] != data["travel_class"]
            for leg in legs
        ):
            raise serializers.ValidationError(
                "Leg flight numbers and cabin types must be valid."
            )
        if any(a["destination"] != b["origin"] for a, b in zip(legs, legs[1:])):
            raise serializers.ValidationError("Adjacent legs must connect.")
        return data
