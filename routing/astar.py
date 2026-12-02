"""Búsqueda A*. Dijkstra usa la misma función con heurística 0."""
import heapq

from core.contracts import (
    Algorithm,
    EdgeKind,
    RouteResult,
    RouteStep,
    TraceStep,
)
from routing.costs import edge_cost, initial_wait, is_station_blocked, real_edge_minutes
from routing.heuristics import estimate

INF = float("inf")


def _no_route(algorithm, nodes_expanded=0, trace=()):
    return RouteResult(found=False, steps=(), total_minutes=0.0, transfers=0,
                       nodes_expanded=nodes_expanded, algorithm=algorithm, trace=trace)


def _open_list(open_heap, closed):
    """Nodos de la lista abierta ordenados por f, sin repetidos ni cerrados."""
    nodes = []
    for _, _, node in sorted(open_heap):
        if node not in closed and node not in nodes:
            nodes.append(node)
    return tuple(nodes)


def search(graph, request, context, heuristic, algorithm, with_trace=False) -> RouteResult:
    origin, destination = request.origin, request.destination
    if origin not in graph.stations or destination not in graph.stations:
        raise ValueError(f"Estacion de origen '{origin}' o destino '{destination}' no existe")

    if (not context.service_open
            or is_station_blocked(origin, context, request.profile, graph)
            or is_station_blocked(destination, context, request.profile, graph)):
        return _no_route(algorithm)

    if origin == destination:
        line_ids = graph.stations[origin].line_ids
        line_id = line_ids[0] if line_ids else next(iter(graph.lines), "")
        step = RouteStep(station_id=origin, line_id=line_id, minutes=0.0)
        return RouteResult(found=True, steps=(step,), total_minutes=0.0, transfers=0,
                           nodes_expanded=0, algorithm=algorithm)

    start_nodes = [node for node in graph.edges if node[0] == origin]
    if not start_nodes:
        return _no_route(algorithm)

    # La cola guarda (f, contador, nodo); el contador sirve para desempatar
    open_heap = []
    counter = 0
    g = {}
    came_from = {}  # nodo -> arista por la que se llegó
    closed = set()
    closed_order = []
    trace = []

    # Empezar en el origen cuesta la espera del primer tren
    for node in start_nodes:
        g[node] = initial_wait(node[1], context)
        heapq.heappush(open_heap, (g[node] + heuristic(graph, node, destination), counter, node))
        counter += 1

    goal = None
    while open_heap:
        f, _, current = heapq.heappop(open_heap)
        if current in closed:
            continue
        closed.add(current)
        closed_order.append(current)
        current_g = g[current]

        if current[0] == destination:
            goal = current
            if with_trace:
                trace.append(TraceStep(current, current_g, 0.0, current_g,
                                       _open_list(open_heap, closed), tuple(closed_order)))
            break

        for edge in graph.edges.get(current, []):
            neighbor = edge.target
            if neighbor in closed:
                continue
            cost = edge_cost(edge, context, request.profile, graph)
            if cost == INF:
                continue
            new_g = current_g + cost
            if new_g < g.get(neighbor, INF):
                g[neighbor] = new_g
                came_from[neighbor] = edge
                heapq.heappush(open_heap, (new_g + heuristic(graph, neighbor, destination), counter, neighbor))
                counter += 1

        if with_trace:
            h = heuristic(graph, current, destination)
            trace.append(TraceStep(current, current_g, h, f,
                                   _open_list(open_heap, closed), tuple(closed_order)))

    nodes_expanded = len(closed_order)
    if goal is None:
        return _no_route(algorithm, nodes_expanded, tuple(trace))

    # Reconstruir el camino desde el destino hacia atrás
    path = []
    node = goal
    while node in came_from:
        edge = came_from[node]
        path.append(edge)
        node = edge.source
    path.reverse()

    # Los minutos reales se calculan sin las penalizaciones del perfil
    first = path[0].source if path else goal
    steps = [RouteStep(station_id=first[0], line_id=first[1], minutes=0.0)]
    minutes = initial_wait(first[1], context)
    transfers = 0
    for edge in path:
        minutes += real_edge_minutes(edge, context)
        steps.append(RouteStep(station_id=edge.target[0], line_id=edge.target[1], minutes=minutes))
        if edge.kind == EdgeKind.TRANSFER:
            transfers += 1

    return RouteResult(found=True, steps=tuple(steps), total_minutes=minutes, transfers=transfers,
                       nodes_expanded=nodes_expanded, algorithm=algorithm, trace=tuple(trace))


def find_route(graph, request, context, with_trace=False) -> RouteResult:
    return search(graph, request, context, estimate, Algorithm.ASTAR, with_trace)
