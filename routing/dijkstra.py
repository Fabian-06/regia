"""Dijkstra: la misma búsqueda que A* pero sin heurística (h = 0)."""
from core.contracts import Algorithm
from routing.astar import search


def find_route(graph, request, context, with_trace=False):
    return search(graph, request, context, lambda *args: 0.0, Algorithm.DIJKSTRA, with_trace)
