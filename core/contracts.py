"""Tipos de datos que se pasan entre módulos.

- Graph:       network    -> routing
- Context:     conditions -> routing
- RouteResult: routing    -> api, web, lab, assistant

Los ids de estación van en minúsculas y con guiones ("felix-u-gomez"), los de
línea son "L1", "L2" y "L3". Tiempos en minutos y distancias en metros.
Más detalle en docs/CONTRATOS.md.
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

# Nodo del grafo: (estación, línea). Una estación con transbordo tiene un
# nodo por cada línea, unidos por una arista de tipo "transfer".
NodeId = tuple[str, str]


# --- Red de metro ---

@dataclass(frozen=True)
class StationInfo:
    id: str
    name: str                  # nombre con tildes, p. ej. "Félix U. Gómez"
    lat: float
    lon: float
    line_ids: tuple[str, ...]
    underground: bool
    has_elevator: bool


@dataclass(frozen=True)
class LineInfo:
    id: str
    name: str
    color: str                    # hexadecimal, p. ej. "#F5A623"
    station_ids: tuple[str, ...]  # en orden, de terminal a terminal


class EdgeKind(str, Enum):
    RIDE = "ride"          # en tren entre dos estaciones seguidas
    TRANSFER = "transfer"  # cambio de línea dentro de una estación


@dataclass(frozen=True)
class Edge:
    """Arista dirigida (para ir y volver hay dos)."""

    source: NodeId
    target: NodeId
    kind: EdgeKind
    minutes: float  # tiempo base, sin esperas ni incidencias
    meters: float


@dataclass(frozen=True)
class Graph:
    stations: dict[str, StationInfo]
    lines: dict[str, LineInfo]
    edges: dict[NodeId, list[Edge]]  # aristas que salen de cada nodo


# --- Estado de la red ---

@dataclass(frozen=True)
class Weather:
    temperature_c: float
    precipitation_mm: float
    is_raining: bool


class IncidentKind(str, Enum):
    STATION_CLOSED = "station_closed"
    LINE_DELAY = "line_delay"


@dataclass(frozen=True)
class Incident:
    kind: IncidentKind
    station_id: str | None  # si es STATION_CLOSED
    line_id: str | None     # si es LINE_DELAY
    extra_minutes: float
    description: str


@dataclass(frozen=True)
class Context:
    when: datetime              # hora de Monterrey
    service_open: bool
    headways: dict[str, float]  # minutos entre trenes por línea
    weather: Weather | None     # None si no hay datos
    incidents: tuple[Incident, ...]


# --- Petición y resultado de una ruta ---

class Profile(str, Enum):
    FASTEST = "fastest"
    FEWEST_TRANSFERS = "fewest_transfers"
    ACCESSIBLE = "accessible"


class Algorithm(str, Enum):
    ASTAR = "astar"
    DIJKSTRA = "dijkstra"


@dataclass(frozen=True)
class RouteRequest:
    origin: str
    destination: str
    profile: Profile = Profile.FASTEST
    when: datetime | None = None  # None = ahora


@dataclass(frozen=True)
class RouteStep:
    """Un punto de la ruta. Si se repite la estación con otra línea es un transbordo."""

    station_id: str
    line_id: str
    minutes: float  # minutos acumulados desde el origen


@dataclass(frozen=True)
class TraceStep:
    """Una iteración de A*, para el laboratorio."""

    node: NodeId
    g: float
    h: float
    f: float
    open: tuple[NodeId, ...]
    closed: tuple[NodeId, ...]


@dataclass(frozen=True)
class RouteResult:
    found: bool
    steps: tuple[RouteStep, ...]
    total_minutes: float
    transfers: int
    nodes_expanded: int
    algorithm: Algorithm
    trace: tuple[TraceStep, ...] = field(default=())
