# Regia · copiloto del Metrorrey

Práctica de Inteligencia Artificial (curso 2026-27): calcula el trayecto óptimo
entre dos estaciones de las líneas 1, 2 y 3 del metro de Monterrey con A*.

## Cómo arrancarlo

```
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

- Planificador: http://localhost:8000/
- Laboratorio A*: http://localhost:8000/lab/
- Centro de control (incidencias): http://localhost:8000/admin/ (hace falta `python manage.py createsuperuser`)

Tests: `python manage.py test`

El asistente funciona sin LLM. Para usar uno, copia `.env.example` como `.env`
y pon en `LLM_API_KEY` la URL de un servidor de Ollama.

## Módulos

| Carpeta | Qué hace | Función de entrada |
|---|---|---|
| `network/` | Datos de la red: estaciones, tiempos, transbordos, accesibilidad | `network.graph.build_graph()` |
| `routing/` | A*, función de coste, heurística y Dijkstra para comparar | `routing.astar.find_route()` |
| `conditions/` | Hora y frecuencias, clima, incidencias | `conditions.context.get_context()` |
| `assistant/` | Frase en lenguaje natural → ruta, y explicación del resultado | `assistant.parser.parse_query()`, `assistant.explainer.explain()` |
| `web/` | Planificador: mapa, formulario, itinerario y chat | página `/` |
| `api/` | Endpoints JSON que usa el frontend | `/api/` |
| `lab/` | Laboratorio A*: la búsqueda paso a paso | página `/lab/` |
| `core/` | Tipos compartidos entre módulos (`contracts.py`) | |
| `config/` | Configuración de Django | |

Los formatos de datos están en `docs/CONTRATOS.md` y hay ejemplos de la API en `docs/ejemplos/`.
