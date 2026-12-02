"""Coste de cada arista según el estado de la red y el perfil elegido."""
from core.contracts import EdgeKind, IncidentKind, Profile

DEFAULT_HEADWAY_MINUTES = 4.0  # si no hay frecuencia para la línea
PENALTY_TRANSFER = 8.0         # perfil "menos transbordos"
PENALTY_RAIN = 3.0             # transbordo en superficie lloviendo
PENALTY_HEAT = 1.5             # transbordo en superficie con mucho calor
EXTREME_HEAT_C = 38.0


def line_delay(line_id, context):
    """Suma de los retrasos activos en una línea."""
    return sum(
        incident.extra_minutes
        for incident in context.incidents
        if incident.kind == IncidentKind.LINE_DELAY and incident.line_id == line_id
    )


def is_station_closed(station_id, context):
    """devuelve true si la estacion esta cerrada por incidencia"""
    return any(incident.kind == IncidentKind.STATION_CLOSED and incident.station_id == station_id
                for incident in context.incidents)


def has_no_elevator(station_id, profile, graph):
    """devuelve true si el perfil es ACCESSIBLE y no tiene ascensor"""
    if profile != Profile.ACCESSIBLE or graph is None:
        return False
    station = graph.stations.get(station_id)
    return station is not None and not station.has_elevator


def is_station_blocked(station_id, context, profile, graph=None):
    """devuelve true si no se puede salir de la estación"""
    return is_station_closed(station_id, context) or has_no_elevator(station_id, profile, graph)


def initial_wait(line_id, context):
    """Espera media al subir a una línea: media frecuencia más los retrasos."""
    headway = context.headways.get(line_id, DEFAULT_HEADWAY_MINUTES)
    return headway / 2.0 + line_delay(line_id, context)


def real_edge_minutes(edge, context):
    """Minutos reales de la arista. En un transbordo se suma la espera del nuevo tren."""
    if edge.kind == EdgeKind.TRANSFER:
        return edge.minutes + initial_wait(edge.target[1], context)
    return edge.minutes


def edge_cost(edge, context, profile, graph=None):
    """Coste que usa la búsqueda: minutos reales más penalizaciones."""
    if is_station_closed(edge.source[0], context) or is_station_closed(edge.target[0], context):
        return float("inf")
    if edge.kind == EdgeKind.TRANSFER and has_no_elevator(edge.target[0], profile, graph):
        return float("inf")
    cost = real_edge_minutes(edge, context)

    if edge.kind == EdgeKind.TRANSFER:
        if profile == Profile.FEWEST_TRANSFERS:
            cost += PENALTY_TRANSFER

        weather = context.weather
        if weather is not None:
            station = graph.stations.get(edge.target[0]) if graph is not None else None
            underground = station is not None and station.underground
            if not underground:
                if weather.is_raining:
                    cost += PENALTY_RAIN
                if weather.temperature_c >= EXTREME_HEAT_C:
                    cost += PENALTY_HEAT

    return max(edge.minutes, cost)
