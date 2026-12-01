"""Vistas de la API. Responsable: persona 6.

La API es el pegamento: recibe la petición del navegador, llama a los módulos
en orden y devuelve JSON. No contiene lógica de rutas.

Formato exacto de entrada y salida: docs/CONTRATOS.md y docs/ejemplos/.
"""
import json
from dataclasses import asdict
from datetime import datetime

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from assistant.explainer import explain
from assistant.parser import parse_query
from conditions.context import get_context
from core.contracts import Algorithm, Profile, RouteRequest
from network.graph import build_graph
from routing import astar, dijkstra


def _error(message, status=400):
    """Respuesta de error, siempre en JSON."""
    return JsonResponse({"error": message}, status=status)


def _pending(detail):
    """Respuesta cuando un módulo aún lanza NotImplementedError."""
    return JsonResponse({"error": "pendiente", "detail": str(detail)}, status=501)


def _read_json(request):
    """Lee el cuerpo de la petición. Devuelve un diccionario o None si no vale."""
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return data


def _parse_when(text):
    """Convierte un texto ISO 8601 en datetime con zona horaria.
    None o "" significa "ahora". Lanza ValueError si el formato no vale."""
    if not text:
        return None
    if not isinstance(text, str):
        raise ValueError("La hora debe ser un texto en formato ISO 8601")
    try:
        when = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError("La hora no tiene un formato válido (ISO 8601)")
    if timezone.is_naive(when):
        # Sin zona horaria: se entiende que es hora de Monterrey.
        when = timezone.make_aware(when)
    return when


def _calculate(graph, route_request, algorithm, with_trace):
    """Pide el contexto y llama al algoritmo elegido. Devuelve (context, result)."""
    context = get_context(route_request.when)
    if algorithm == Algorithm.DIJKSTRA:
        result = dijkstra.find_route(graph, route_request, context, with_trace)
    else:
        result = astar.find_route(graph, route_request, context, with_trace)
    return context, result


@require_GET
def health(request):
    """GET /api/health/ : comprueba que el servidor está en marcha."""
    return JsonResponse({"status": "ok", "app": "regia"})


@require_GET
def stations(request):
    """GET /api/stations/ : estaciones y líneas para el mapa y los desplegables.

    No se devuelve graph.edges: sus claves son tuplas y JSON no las admite.
    """
    try:
        graph = build_graph()
    except NotImplementedError as e:
        return _pending(e)

    return JsonResponse({
        "stations": [asdict(s) for s in graph.stations.values()],
        "lines": [asdict(line) for line in graph.lines.values()],
    })


@require_GET
def context(request):
    """GET /api/context/ : estado actual de la red (hora, clima, incidencias)."""
    try:
        ctx = get_context()
    except NotImplementedError as e:
        return _pending(e)
    return JsonResponse(asdict(ctx))


@require_POST
def route(request):
    """POST /api/route/ : calcula una ruta.

    Entrada (JSON): origin, destination y, opcionales, profile, when,
    algorithm ("astar" o "dijkstra") y trace (true para el Laboratorio A*).
    """
    data = _read_json(request)
    if data is None:
        return _error("El cuerpo de la petición no es un JSON válido")

    origin = data.get("origin")
    destination = data.get("destination")
    if not origin or not destination:
        return _error("Faltan la estación de origen o la de destino")

    try:
        graph = build_graph()
        if origin not in graph.stations:
            raise ValueError(f"La estación de origen '{origin}' no existe")
        if destination not in graph.stations:
            raise ValueError(f"La estación de destino '{destination}' no existe")

        profile = Profile(data.get("profile") or "fastest")
        algorithm = Algorithm(data.get("algorithm") or "astar")
        when = _parse_when(data.get("when"))
        with_trace = data.get("trace") is True

        route_request = RouteRequest(
            origin=origin, destination=destination, profile=profile, when=when
        )
        _, result = _calculate(graph, route_request, algorithm, with_trace)
    except NotImplementedError as e:
        return _pending(e)
    except (ValueError, TypeError) as e:
        return _error(str(e))

    return JsonResponse(asdict(result))


@require_POST
def assistant(request):
    """POST /api/assistant/ : consulta en lenguaje natural.

    Entrada (JSON): {"text": "..."}.
    Salida: {"request": ..., "result": ..., "explanation": "..."}.
    """
    data = _read_json(request)
    if data is None:
        return _error("El cuerpo de la petición no es un JSON válido")

    text = data.get("text")
    if not isinstance(text, str) or not text.strip():
        return _error("Escribe una frase, por ejemplo: «de Talleres a Exposición»")

    try:
        graph = build_graph()
        route_request = parse_query(text, graph)
        ctx, result = _calculate(graph, route_request, Algorithm.ASTAR, False)
        explanation = explain(result, ctx, graph)
    except NotImplementedError as e:
        return _pending(e)
    except ValueError as e:
        # El asistente no ha entendido la frase: el mensaje se muestra tal cual.
        return _error(str(e))

    return JsonResponse({
        "request": asdict(route_request),
        "result": asdict(result),
        "explanation": explanation,
    })
