from django.contrib import admin

from .models import Enrichment


@admin.register(Enrichment)
class EnrichmentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "flight",
        "status",
        "attempt_count",
        "price",
        "currency",
        "created_at",
        "started_at",
        "completed_at",
    )
    search_fields = ("id", "flight__upstream_id")
    list_filter = ("status", "created_at")
    list_select_related = ("flight",)
    readonly_fields = tuple(field.name for field in Enrichment._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
