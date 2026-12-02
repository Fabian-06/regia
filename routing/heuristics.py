"""Heurística de A*: distancia en línea recta recorrida a la velocidad máxima."""
import math

EARTH_RADIUS_M = 6371000.0
MAX_SPEED_KMH = 80  # el tren nunca va más rápido, así h no sobreestima


def haversine_meters(lat1, lon1, lat2, lon2):
    """Distancia en metros entre dos coordenadas."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return EARTH_RADIUS_M * c


def estimate(graph, node, destination):
    """Minutos mínimos para llegar desde node hasta la estación destino."""
    station_id = node[0]
    if station_id == destination:
        return 0.0
    a = graph.stations[station_id]
    b = graph.stations[destination]
    meters_per_minute = MAX_SPEED_KMH * 1000 / 60
    return haversine_meters(a.lat, a.lon, b.lat, b.lon) / meters_per_minute
