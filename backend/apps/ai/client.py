"""Thin client for the local Ollama HTTP API (AGENTS.md §4).

Django is the only component allowed to talk to Ollama; the endpoint is
never exposed to the browser. Non-streaming JSON output only.
"""

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class OllamaUnavailable(Exception):
    """Ollama is unreachable, timed out, or returned a server error."""


class OllamaError(Exception):
    """Ollama responded but the completion payload was unusable."""


def ollama_generate(
    prompt: str,
    *,
    json_schema: dict | None = None,
    num_ctx: int = 16384,
    num_predict: int = 6144,
    temperature: float = 0.4,
) -> str:
    """Run a single non-streaming JSON completion and return raw text.

    When `json_schema` is given it is passed as Ollama's `format`, which
    grammar-constrains decoding to that shape. `num_ctx`/`num_predict`
    default to the largest safe envelope; callers with smaller outputs
    (e.g. roadmaps) should pass tighter values — on CPU every predicted
    token costs real seconds.
    """
    url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate"
    payload = {
        "model": settings.OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "format": json_schema if json_schema is not None else "json",
        "options": {
            "temperature": temperature,
            # Prompt + roadmap JSON can exceed Ollama's 4096 default context,
            # which would silently truncate the JSON and fail validation.
            "num_ctx": num_ctx,
            "num_predict": num_predict,
        },
    }
    try:
        response = requests.post(
            url, json=payload, timeout=settings.OLLAMA_TIMEOUT_SECONDS
        )
    except requests.RequestException as exc:
        logger.warning("Ollama request failed: %s", exc)
        raise OllamaUnavailable("Ollama request failed.") from exc

    if response.status_code != 200:
        logger.warning("Ollama returned HTTP %s", response.status_code)
        raise OllamaUnavailable("Ollama returned an error.")

    try:
        data = response.json()
        text = data["response"]
    except (ValueError, KeyError, TypeError) as exc:
        raise OllamaError("Ollama returned an unexpected payload.") from exc

    if not isinstance(text, str) or not text.strip():
        raise OllamaError("Ollama returned an empty completion.")

    # Token-usage telemetry only — never log prompt or completion content.
    logger.info(
        "ollama.generate model=%s prompt_eval=%s eval=%s",
        settings.OLLAMA_MODEL,
        data.get("prompt_eval_count"),
        data.get("eval_count"),
    )
    return text
