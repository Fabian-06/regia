"""Convierte una frase del usuario en un RouteRequest."""
import json
import re
import unicodedata

from assistant import llm
from datetime import datetime
from zoneinfo import ZoneInfo

def normalizar(text: str) -> str:
    """Minúsculas, sin tildes, sin signos y con un solo espacio entre palabras."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return " ".join(text.split())


def detectar_perfil(text: str) -> Profile:
    if any(word in text for word in ACCESSIBLE_WORDS):
        return Profile.ACCESSIBLE
    if any(word in text for word in NO_TRANSFER_WORDS):
        return Profile.FEWEST_TRANSFERS
    return Profile.FASTEST


def extraer_estaciones(text: str, graph: Graph) -> tuple[str, str]:
    """Buscamos en el texto las estaciones de origen como de destino y luego con palabras clave decidimos cual es el origen
    y cual es el destino para dar la respuesta correcta"""
    posibles = [(normalizar(station.name), station.id) for station in graph.stations.values()]
    posibles.sort(key=lambda x: len(x[0]), reverse=True)

    texto_busqueda = text
    encontradas = []
    for name, station_id in posibles:
        for coincidencia in re.finditer(rf"\b{re.escape(name)}\b", texto_busqueda):
            encontradas.append((coincidencia.start(), station_id))
            texto_busqueda = (texto_busqueda[:coincidencia.start()] + " " *(coincidencia.end() - coincidencia.start())
                            + texto_busqueda[coincidencia.end():])
    encontradas.sort(key=lambda x: x[0])
    if len(encontradas) < 2:
        raise ValueError("No se ha entendido la estación de origen o destino")
    (pos1, id1), (pos2, id2) = encontradas[:2]
    if(id1 == id2):
        raise ValueError("El origen y el destino son la misma estación")

    remaining = text
    found = []
    for name, station_id in names:
        match = re.search(rf"\b{re.escape(name)}\b", remaining)
        if match:
            found.append((match.start(), station_id))
            # Se tapa con espacios para no volver a encontrarlo
            start, end = match.span()
            remaining = remaining[:start] + " " * (end - start) + remaining[end:]

    found.sort()
    if len(found) < 2:
        raise ValueError("No se ha entendido la estacion de origen o destino")
    (pos1, id1), (pos2, id2) = found[:2]

    # Mira la palabra anterior a cada estación ("de", "a", "desde"...)
    before1 = text[:pos1].split()
    before2 = text[:pos2].split()
    word1 = before1[-1] if before1 else ""
    word2 = before2[-1] if before2 else ""

    # "a X desde Y": el orden va al revés
    if word2 in FROM_WORDS and word1 in TO_WORDS:
        return id2, id1
    else:
        return id1, id2
    
def extraer_hora(text: str) -> datetime | None:
    m = re.search(r"\ba las?\s+(\d{1,2})(?::(\d{2}))?\b", text.lower())
    if not m:
        return None
    hora = int(m.group(1))
    minuto = int(m.group(2) or 0)
    if 0 <= hora <= 23 and 0 <= minuto <= 59:
        return datetime.now(ZoneInfo("America/Monterrey")).replace(
            hour=hora, minute=minuto, second=0, microsecond=0
        )
    return None


def parse_sin_llm(text: str, graph: Graph) -> RouteRequest:
    text = normalizar(text)
    origin, destination = extraer_estaciones(text, graph)
    return RouteRequest(origin=origin, destination=destination, profile=detectar_perfil(text))


def construir_prompt(graph: Graph) -> str:
    estaciones = "\n".join(f"- {s.id}: {s.name}" for s in graph.stations.values())
    return (
        "Eres un extractor de parámetros para un planificador de rutas de metro.\n"
        "Tu única tarea es leer la frase del usuario y extraer tres datos: "
        "origin, destination y profile. Nunca calcules ni sugieras rutas.\n"
        "Estaciones válidas (usa solo estos ids, como aparecen):\n"
        f"{estaciones}\n"
        "Perfiles válidos:\n"
        '- "fastest": menor tiempo total, uso por defecto\n'
        '- "fewest_transfers": el usuario quiere evitar transbordos, no cambiar de tren o línea, o ir directo\n'
        '- "accessible": el usuario necesita ascensor o va en silla de ruedas\n'
        "Reglas:\n"
        "- origin y destination deben ser ids de la lista anterior\n"
        "- Si falta el origen o el destino, ponlo como null. No inventes estaciones\n"
        "- Responde únicamente con un objeto JSON válido, sin texto adicional,"
        " sin explicaciones y sin bloques de codigo\n"
        "\n"
        "Formato exacto de la respuesta:\n"
        '{"origin": "<id o null>", "destination": "<id o null>", "profile": "<perfil>"}'
    )


def resolver_id(value, graph: Graph):
    """Devuelve el id de la estación. Acepta también el nombre, porque los
    modelos pequeños a veces responden con el nombre en vez del id."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    if value in graph.stations:
        return value
    norm = normalizar(value)
    for station in graph.stations.values():
        if normalizar(station.name) == norm or normalizar(station.id) == norm:
            return station.id
    return None


    json_bueno = re.search(r"\{.*?\}", respuesta, re.DOTALL)
    if not json_bueno:
        raise json.JSONDecodeError("No se encontró JSON",respuesta, 0)

    # Nos quedamos solo con el JSON por si el modelo añade texto alrededor
    match = re.search(r"\{.*\}", respuesta, re.DOTALL)
    if not match:
        raise json.JSONDecodeError("No se encontró JSON", respuesta, 0)
    data = json.loads(match.group(0))

    if not data.get("origin"):
        raise ValueError("No he entendido la estación de origen")
    if not data.get("destination"):
        raise ValueError("No he entendido la estación de destino")

    origin = resolver_id(data["origin"], graph)
    destination = resolver_id(data["destination"], graph)
    if origin is None or destination is None:
        raise ValueError("El asistente devolvió una estacion que no existe")
    if origin == destination:
        raise ValueError("El origen y el destino son la misma estación")

    try:
        profile = Profile(data.get("profile") or "fastest")
    except ValueError:
        profile = Profile.FASTEST
    return RouteRequest(origin=origin, destination=destination, profile=profile)


def parse_query(text: str, graph: Graph) -> RouteRequest:
    """Usa el LLM si está disponible; si falla o no hay, se hace sin él."""
    if llm.is_available():
        try:
            res = parse_con_llm(text,graph)
        except (RuntimeError,json.JSONDecodeError, ValueError):
            res = parse_sin_llm(text,graph)
    else:
        res = parse_sin_llm(text,graph)
    hora = extraer_hora(text)
    if hora is not None:
        return RouteRequest(origin=res.origin, destination=res.destination,profile=res.profile, when=hora)
    return res
