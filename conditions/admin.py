# Centro de control: las incidencias se gestionan desde /admin/
from django.contrib import admin

from .models import NetworkIncident


@admin.register(NetworkIncident)
class NetworkIncidentAdmin(admin.ModelAdmin):
    list_display = ("description", "kind", "station_id", "line_id", "extra_minutes",
                    "is_active", "created_at")
    list_filter = ("is_active", "kind", "line_id")
    list_editable = ("is_active",)
    search_fields = ("description", "station_id", "line_id")
