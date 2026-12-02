"""Construye el grafo del metro a partir de data/metro.json."""
import json
from functools import lru_cache
from pathlib import Path

from core.contracts import Edge, EdgeKind, Graph, LineInfo, StationInfo

DATA_PATH = Path(__file__).parent / "data" / "metro.json"


def _connect(edges, a, b, kind, minutes, meters):
    """Añade la arista a -> b y su vuelta b -> a."""
    minutes, meters = float(minutes), float(meters)
    edges[a].append(Edge(a, b, kind, minutes, meters))
    edges[b].append(Edge(b, a, kind, minutes, meters))


@lru_cache(maxsize=1)
def build_graph() -> Graph:
    with DATA_PATH.open(encoding="utf-8") as f:
        data = json.load(f)

    stations = {
        s["id"]: StationInfo(
            id=s["id"],
            name=s["name"],
            lat=float(s["lat"]),
            lon=float(s["lon"]),
            line_ids=tuple(s["line_ids"]),
            underground=bool(s["underground"]),
            has_elevator=bool(s["has_elevator"]),
        )
        for s in data["stations"]
    }

    lines = {
        line["id"]: LineInfo(
            id=line["id"],
            name=line["name"],
            color=line["color"],
            station_ids=tuple(line["station_ids"]),
        )
        for line in data["lines"]
    }

    # Un nodo por cada par (estación, línea)
    edges = {(s.id, line_id): [] for s in stations.values() for line_id in s.line_ids}

    for seg in data["segments"]:
        line_id = seg["line_id"]
        _connect(edges, (seg["from"], line_id), (seg["to"], line_id),
                 EdgeKind.RIDE, seg["minutes"], seg["meters"])

    for tr in data["transfers"]:
        station = tr["station_id"]
        _connect(edges, (station, tr["from_line"]), (station, tr["to_line"]),
                 EdgeKind.TRANSFER, tr["minutes"], tr["meters"])

    return Graph(stations=stations, lines=lines, edges=edges)
