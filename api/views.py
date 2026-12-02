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


def _error(message):
    return JsonResponse({"error": message}, status=400)


def _read_json(request):
    """lee el cuerpo como diccionario o devuelve None si no es un json valido"""
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _parse_when(text):
    """convierte la fecha de texto ISO 8601 a datetime o devuelve None si viene vacia"""
    if not text:
        return None
    if not isinstance(text, str):
        raise ValueError("La hora debe ser un texto en formato ISO 8601")
    try:
        when = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError("La hora no tiene un formato válido (ISO 8601)")
    # si llega sin zona horaria asumimos que es hora de Monterrey
    if timezone.is_naive(when):
        when = timezone.make_aware(when)
    return when


def _calculate(graph, route_request, algorithm, with_trace):
    context = get_context(route_request.when)
    module = dijkstra if algorithm == Algorithm.DIJKSTRA else astar
    return context, module.find_route(graph, route_request, context, with_trace)


@require_GET
def health(request):
    return JsonResponse({"status": "ok", "app": "regia"})


@require_GET
def stations(request):
    # no mandamos las aristas porque sus claves son tuplas y en json no valen
    graph = build_graph()
    return JsonResponse({
        "stations": [asdict(s) for s in graph.stations.values()],
        "lines": [asdict(line) for line in graph.lines.values()],
    })


@require_GET
def context(request):
    return JsonResponse(asdict(get_context()))


@require_POST
def route(request):
    """calcula una ruta con origin destination y los campos opcionales"""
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

        route_request = RouteRequest(origin=origin, destination=destination, profile=profile, when=when)
        _, result = _calculate(graph, route_request, algorithm, data.get("trace") is True)
    except (ValueError, TypeError) as e:
        return _error(str(e))

    return JsonResponse(asdict(result))


@require_POST
def assistant(request):
    """recibe una frase en texto la interpreta calcula la ruta y devuelve la explicacion"""
    data = _read_json(request)
    if data is None:
        return _error("El cuerpo de la petición no es un JSON válido")

    text = data.get("text")
    if not isinstance(text, str) or not text.strip():
        return _error("Escribe una frase, por ejemplo: 'de Talleres a Exposición'")

    try:
        graph = build_graph()
        route_request = parse_query(text, graph)
        ctx, result = _calculate(graph, route_request, Algorithm.ASTAR, False)
        explanation = explain(result, ctx, graph)
    except ValueError as e:
        return _error(str(e))

    return JsonResponse({
        "request": asdict(route_request),
        "result": asdict(result),
        "explanation": explanation,
    })
