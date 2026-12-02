"""Explica una ruta ya calculada, con el LLM o con una plantilla de texto."""
from assistant import llm
from core.contracts import Context, Graph, RouteResult

SYSTEM_PROMPT = (
    "Eres un asistente de metro que redacta explicaciones breves en español "
    "(2 o 3 frases) sobre una ruta ya calculada.\n"
    "Reglas:\n"
    "- Usa únicamente los datos que te paso\n"
    "- Prohibido inventarse tiempos\n"
    "- Prohibido inventarse estaciones\n"
    "- Prohibido inventarse líneas\n"
    "- Prohibido inventarse retrasos\n"
    "- Prohibido inventarse rutas alternativas\n"
    "- Responde en texto plano, sin formato Markdown ni asteriscos\n"
)


def _transfer_stations(result: RouteResult, graph: Graph) -> list[str]:
    """Nombres de las estaciones donde se cambia de línea."""
    names = []
    for a, b in zip(result.steps, result.steps[1:]):
        if a.station_id == b.station_id and a.line_id != b.line_id:
            names.append(graph.stations[a.station_id].name)
    return names


def _incidents(context: Context) -> str:
    return ", ".join(incident.description for incident in context.incidents)


def _origin_and_destination(result: RouteResult, graph: Graph) -> tuple[str, str]:
    return (graph.stations[result.steps[0].station_id].name,
            graph.stations[result.steps[-1].station_id].name)


def explain_sin_llm(result: RouteResult, context: Context, graph: Graph) -> str:
    if not result.found or not result.steps:
        if not context.service_open:
            return "El servicio de metro está cerrado a esta hora"
        text = "No hay una ruta disponible para este trayecto"
        if context.incidents:
            text += ". Incidencias activas: " + _incidents(context)
        return text

    origin, destination = _origin_and_destination(result, graph)
    text = f"Para ir desde {origin} hasta {destination} tardamos {result.total_minutes:.1f} minutos"
    if result.transfers == 0:
        text += " sin transbordos"
    else:
        text += f", con {result.transfers} transbordo(s) en: " + ", ".join(_transfer_stations(result, graph))
    if context.incidents:
        text += ". Incidencias activas: " + _incidents(context)
    return text


def explain_con_llm(result: RouteResult, context: Context, graph: Graph) -> str:
    # El LLM solo redacta: le pasamos los datos ya calculados
    origin, destination = _origin_and_destination(result, graph)
    transfers = ", ".join(_transfer_stations(result, graph)) if result.transfers else "Ninguno"
    incidents = _incidents(context) if context.incidents else "Ninguna"
    data = (f"Origen: {origin}, Destino: {destination}, Tiempo: {result.total_minutes:.1f} minutos, "
            f"Transbordos: {transfers}, Incidencias activas: {incidents}")

    answer = llm.complete(SYSTEM_PROMPT, data).strip()
    if not answer:
        raise RuntimeError("Respuesta vacía del LLM")
    return answer


def explain(result: RouteResult, context: Context, graph: Graph) -> str:
    """Usa el LLM si hay ruta y está disponible; si no, o si falla, la plantilla."""
    if result.found and result.steps and llm.is_available():
        try:
            return explain_con_llm(result, context, graph)
        except RuntimeError:
            pass
    return explain_sin_llm(result, context, graph)
