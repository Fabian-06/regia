"""Clima actual de Monterrey con la API de Open-Meteo."""
import json
import urllib.error
import urllib.request

from django.core.cache import cache

from core.contracts import Weather

CACHE_KEY = "conditions:monterrey_weather"
CACHE_TTL_SECONDS = 600  # 10 minutos
MONTERREY_WEATHER_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=25.6866&longitude=-100.3161"
    "&current=temperature_2m,precipitation,rain"
)


def fetch_weather() -> Weather | None:
    """Devuelve el clima actual o None si la API falla (nunca lanza excepción)."""
    cached = cache.get(CACHE_KEY)
    if cached is not None:
        return cached

    try:
        request = urllib.request.Request(
            MONTERREY_WEATHER_URL, headers={"User-Agent": "RegiaMetrorreyCopilot/1.0"}
        )
        with urllib.request.urlopen(request, timeout=3.0) as response:
            if response.status != 200:
                return None
            payload = json.loads(response.read().decode("utf-8"))

        current = payload["current"]
        temperature = float(current["temperature_2m"])
        precipitation = float(current.get("precipitation", 0.0))
        rain = float(current.get("rain", 0.0))
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, TypeError):
        return None

    weather = Weather(
        temperature_c=temperature,
        precipitation_mm=precipitation,
        is_raining=precipitation > 0.0 or rain > 0.0,
    )
    cache.set(CACHE_KEY, weather, timeout=CACHE_TTL_SECONDS)
    return weather
