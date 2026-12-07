import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Cabin = Literal["Economy", "Premium Economy", "Business", "First"]
Airport = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
Nonempty = Annotated[str, Field(min_length=1)]
Schedule = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}(?::\d{2})?$")]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    @field_validator("*", mode="after")
    @classmethod
    def nonblank(cls, value):
        if isinstance(value, str) and not value.strip():
            raise ValueError("Strings must not be blank")
        return value


class Leg(StrictModel):
    origin: Airport
    destination: Airport
    departure_time: Schedule
    arrival_time: Schedule
    flight_number: Nonempty
    aircraft_type: Nonempty
    cabin_type: Cabin
    duration: Annotated[int, Field(ge=0)]
    layover_time: Annotated[str, Field(pattern=r"^\d+(?:\.\d+)?$")]
    distance: Annotated[int, Field(ge=0)]

    @field_validator("departure_time", "arrival_time")
    @classmethod
    def valid_schedule(cls, value: str) -> str:
        datetime.fromisoformat(value)
        return value


class Offer(StrictModel):
    id: Annotated[str, Field(min_length=1, max_length=255)]
    travel_class: Cabin
    origin: Airport
    destination: Airport
    departure_time: Schedule
    arrival_time: Schedule
    flight_numbers: Annotated[list[Nonempty], Field(min_length=1)]
    legs: Annotated[list[Leg], Field(min_length=1)]
    last_seen: Nonempty

    @field_validator("last_seen")
    @classmethod
    def aware_timestamp(cls, value: str) -> str:
        if not re.search(r"(?:Z|[+-]\d{2}:\d{2})$", value):
            raise ValueError("An explicit offset is required")
        datetime.fromisoformat(value)
        return value

    @model_validator(mode="after")
    def itinerary_is_consistent(self):
        first, last = self.legs[0], self.legs[-1]
        if (self.origin, self.destination) != (first.origin, last.destination):
            raise ValueError("Itinerary endpoints do not match")
        try:
            if (
                datetime.fromisoformat(self.departure_time),
                datetime.fromisoformat(self.arrival_time),
            ) != (
                datetime.fromisoformat(first.departure_time),
                datetime.fromisoformat(last.arrival_time),
            ):
                raise ValueError("Itinerary schedules do not match")
        except ValueError as exc:
            raise ValueError("Invalid or inconsistent itinerary schedules") from exc
        normalize = lambda value: "".join(value.split()).upper()
        if any(not normalize(number) for number in self.flight_numbers) or [
            normalize(number) for number in self.flight_numbers
        ] != [normalize(leg.flight_number) for leg in self.legs]:
            raise ValueError("Flight numbers do not match")
        if any(leg.cabin_type != self.travel_class for leg in self.legs) or any(
            a.destination != b.origin for a, b in zip(self.legs, self.legs[1:])
        ):
            raise ValueError("Invalid cabin or connection")
        return self
