from typing import Any

from .models import Flight, FlightLeg


class FlightRepository:
    def save_offer(self, offer: dict[str, Any]) -> Flight:
        flight, _ = Flight.objects.get_or_create(
            upstream_id=offer["id"],
            defaults={
                "travel_class": offer["travel_class"],
                "last_seen": offer["last_seen"],
            },
        )
        flight = Flight.objects.select_for_update().get(pk=flight.pk)
        flight.travel_class = offer["travel_class"]
        flight.last_seen = offer["last_seen"]
        flight.save(update_fields=["travel_class", "last_seen"])
        flight.legs.all().delete()
        legs = []
        for position, source in enumerate(offer["legs"]):
            values = dict(source)
            departure = values.pop("departure_time")
            arrival = values.pop("arrival_time")
            legs.append(
                FlightLeg(
                    flight=flight,
                    position=position,
                    departure_date=departure.date(),
                    departure_time=departure.time(),
                    arrival_date=arrival.date(),
                    arrival_time=arrival.time(),
                    **values
                )
            )
        FlightLeg.objects.bulk_create(legs)
        return flight
