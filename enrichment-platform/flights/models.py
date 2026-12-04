from django.db import models
from django.db.models import Q


class Flight(models.Model):
    upstream_id = models.CharField(max_length=255, unique=True)
    travel_class = models.CharField(max_length=15)
    last_seen = models.DateTimeField()

    def __str__(self):
        return self.upstream_id


class FlightLeg(models.Model):
    flight = models.ForeignKey(Flight, related_name="legs", on_delete=models.CASCADE)
    position = models.PositiveIntegerField()
    origin = models.CharField(max_length=3)
    destination = models.CharField(max_length=3)
    departure_date = models.DateField()
    departure_time = models.TimeField()
    arrival_date = models.DateField()
    arrival_time = models.TimeField()
    flight_number = models.TextField()
    aircraft_type = models.TextField()
    cabin_type = models.CharField(max_length=15)
    duration = models.PositiveBigIntegerField()
    layover_time = models.DecimalField(max_digits=20, decimal_places=6)
    distance = models.PositiveBigIntegerField()

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(
                fields=["flight", "position"], name="unique_flight_leg_position"
            ),
            models.CheckConstraint(
                condition=Q(layover_time__gte=0), name="flight_leg_layover_nonnegative"
            ),
        ]

    def __str__(self):
        return f"{self.flight} - {self.flight_number}"
