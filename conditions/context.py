"""Construye el Context: hora, frecuencias, clima e incidencias activas."""
from datetime import datetime

from core.contracts import Context, Incident, IncidentKind

from .clock import headways, is_service_open, now_monterrey, to_monterrey
from .models import NetworkIncident
from .weather import fetch_weather


def get_context(when: datetime | None = None) -> Context:
    # El clima solo se consulta para "ahora"; para otra hora no aplica
    if when is None:
        when = now_monterrey()
        weather = fetch_weather()
    else:
        when = to_monterrey(when)
        weather = None

    incidents = tuple(
        Incident(
            kind=IncidentKind(record.kind),
            station_id=record.station_id or None,
            line_id=record.line_id or None,
            extra_minutes=float(record.extra_minutes),
            description=record.description,
        )
        for record in NetworkIncident.objects.filter(is_active=True)
    )

    return Context(
        when=when,
        service_open=is_service_open(when),
        headways=headways(when),
        weather=weather,
        incidents=incidents,
    )
