import uuid

from django.db import models
from django.db.models import Q

STATUS_CHOICES = [
    ("pending", "Pending"),
    ("processing", "Processing"),
    ("retrying", "Retrying"),
    ("completed", "Completed"),
    ("not_found", "Not found"),
    ("failed", "Failed"),
]


class Enrichment(models.Model):

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    flight = models.ForeignKey(
        "flights.Flight", on_delete=models.PROTECT, related_name="enrichments"
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
    attempt_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    price = models.DecimalField(max_digits=20, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, null=True, blank=True)
    observed_at = models.DateTimeField(null=True, blank=True)
    error_code = models.TextField(null=True, blank=True)
    error_message = models.TextField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["status", "created_at"], name="enrichment_status_created_idx"
            )
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=[value for value, _ in STATUS_CHOICES]),
                name="enrichment_valid_status",
            ),
            models.CheckConstraint(
                condition=Q(price__isnull=True) | Q(price__gte=0),
                name="enrichment_price_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="completed",
                        price__isnull=False,
                        currency__isnull=False,
                        observed_at__isnull=False,
                    )
                    & ~Q(currency="")
                )
                | (
                    ~Q(status="completed")
                    & Q(
                        price__isnull=True,
                        currency__isnull=True,
                        observed_at__isnull=True,
                    )
                ),
                name="enrichment_result_consistent",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status__in=["failed", "not_found"],
                        error_code__isnull=False,
                        error_message__isnull=False,
                    )
                    & ~Q(error_code="")
                    & ~Q(error_message="")
                )
                | (
                    ~Q(status__in=["failed", "not_found"])
                    & Q(error_code__isnull=True, error_message__isnull=True)
                ),
                name="enrichment_error_consistent",
            ),
        ]

    def __str__(self):
        return str(self.pk)
