"""Conexión con el LLM, que corre en un servidor de Ollama."""
import json
import urllib.request

from django.conf import settings


def is_available() -> bool:
    return bool(getattr(settings, "LLM_API_KEY", "").strip())


def complete(system_prompt: str, user_text: str) -> str:
    """Manda el prompt a Ollama y devuelve su respuesta. Lanza RuntimeError si falla."""
    # En LLM_API_KEY se guarda la URL del servidor de Ollama
    base_url = getattr(settings, "LLM_API_KEY", "").strip().rstrip("/")
    model = getattr(settings, "LLM_MODEL", "qwen3.5:2b").strip()
    if not base_url:
        raise RuntimeError("LLM no configurado")

    body = {
        "model": model,
        "stream": False,
        "think": False,
        "options": {"temperature": 0.1},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text},
        ],
    }
    try:
        req = urllib.request.Request(f"{base_url}/api/chat",
                                    data=json.dumps(modelo).encode("utf-8"),
                                    headers={"Content-Type": "application/json"},
                                    method="POST",)
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["message"]["content"].strip()
    except Exception as exc:
        raise RuntimeError(f"Error al consultar el LLM: {exc}") from exc
