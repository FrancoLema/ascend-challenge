from django.contrib import admin

from .models import Flight, FlightLeg


class ReadOnlyAdminMixin:
    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class FlightLegInline(ReadOnlyAdminMixin, admin.TabularInline):
    model = FlightLeg
    fields = tuple(
        field.name for field in FlightLeg._meta.fields if field.name != "flight"
    )
    readonly_fields = fields
    ordering = ("position",)
    extra = 0
    can_delete = False


@admin.register(Flight)
class FlightAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = ("upstream_id", "travel_class", "last_seen")
    search_fields = (
        "upstream_id",
        "legs__flight_number",
        "legs__origin",
        "legs__destination",
    )
    list_filter = ("travel_class",)
    readonly_fields = ("upstream_id", "travel_class", "last_seen")
    inlines = (FlightLegInline,)


@admin.register(FlightLeg)
class FlightLegAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = (
        "flight",
        "position",
        "flight_number",
        "origin",
        "destination",
        "departure_date",
        "departure_time",
    )
    search_fields = ("flight__upstream_id", "flight_number", "origin", "destination")
    list_filter = ("cabin_type", "origin", "destination")
    readonly_fields = tuple(field.name for field in FlightLeg._meta.fields)
