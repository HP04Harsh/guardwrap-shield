"""Token counting and model-aware dollar-cost calculation utilities."""

from __future__ import annotations

import json
from typing import Any

try:
    import tiktoken  # type: ignore
except ImportError:  # pragma: no cover
    tiktoken = None  # type: ignore

_ENCODING: Any = None

# Standard published USD rates per 1,000 tokens: (input_per_1k, output_per_1k).
MODEL_PRICING_PER_1K: dict[str, tuple[float, float]] = {
    "llama-3.3-70b-versatile": (0.00059, 0.00079),
    "llama-3.1-8b-instant": (0.00005, 0.00008),
    "llama3-70b-8192": (0.00059, 0.00079),
    "llama3-8b-8192": (0.00005, 0.00008),
    "mixtral-8x7b-32768": (0.00024, 0.00024),
    "gemma2-9b-it": (0.00020, 0.00020),
    "gpt-4o": (0.00250, 0.01000),
    "gpt-4o-mini": (0.00015, 0.00060),
    "o1": (0.01500, 0.06000),
    "o3-mini": (0.00110, 0.00440),
    "claude-3-5-sonnet": (0.00300, 0.01500),
    "claude-3-5-haiku": (0.00080, 0.00400),
    "gemini-2.5-flash": (0.00015, 0.00060),
    "gemini-2.5-pro": (0.00125, 0.01000),
}

DEFAULT_INPUT_COST_PER_1K = 0.00059
DEFAULT_OUTPUT_COST_PER_1K = 0.00079


def _get_encoding() -> Any:
    global _ENCODING
    if _ENCODING is None and tiktoken is not None:
        try:
            _ENCODING = tiktoken.get_encoding("cl100k_base")
        except Exception:
            _ENCODING = False
    return _ENCODING if _ENCODING is not False else None


def count_tokens(text: Any) -> int:
    """Count tokens using tiktoken if available, otherwise a 4-char/token estimate."""
    if text is None:
        return 0
    if not isinstance(text, str):
        try:
            text = json.dumps(text, ensure_ascii=False, default=str)
        except Exception:
            text = str(text)
    if not text:
        return 0

    enc = _get_encoding()
    if enc is not None:
        try:
            return len(enc.encode(text))
        except Exception:
            pass
    return max(1, round(len(text) / 4.0))


def extract_usage(response: Any) -> tuple[int, int] | None:
    """Extract exact (prompt_tokens, completion_tokens) from SDK/dict responses."""
    usage = getattr(response, "usage", None)
    if usage is None and isinstance(response, dict):
        usage = response.get("usage")
    if usage is None:
        return None

    def _pick(obj: Any, *names: str) -> int | None:
        for name in names:
            val = obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)
            if isinstance(val, int):
                return val
        return None

    prompt = _pick(usage, "prompt_tokens", "input_tokens")
    completion = _pick(usage, "completion_tokens", "output_tokens")
    if prompt is not None or completion is not None:
        return (prompt or 0, completion or 0)
    return None


def extract_model_name(response: Any) -> str | None:
    """Extract model identifier from SDK/dict responses if present."""
    model = getattr(response, "model", None)
    if model is None and isinstance(response, dict):
        model = response.get("model")
    return str(model) if model else None


def resolve_token_rates(
    model: str | None = None,
    input_cost_per_1k: float | None = None,
    output_cost_per_1k: float | None = None,
) -> tuple[float, float]:
    """Resolve (input_cost_per_1k, output_cost_per_1k) from overrides or model table."""
    if input_cost_per_1k is not None and output_cost_per_1k is not None:
        return float(input_cost_per_1k), float(output_cost_per_1k)

    if model:
        normalized = model.strip().lower()
        for key, rates in MODEL_PRICING_PER_1K.items():
            if normalized == key or normalized.startswith(key) or key in normalized:
                return (
                    float(input_cost_per_1k) if input_cost_per_1k is not None else rates[0],
                    float(output_cost_per_1k) if output_cost_per_1k is not None else rates[1],
                )

    return (
        float(input_cost_per_1k) if input_cost_per_1k is not None else DEFAULT_INPUT_COST_PER_1K,
        float(output_cost_per_1k) if output_cost_per_1k is not None else DEFAULT_OUTPUT_COST_PER_1K,
    )


def compute_call_cost(
    prompt_tokens: int,
    completion_tokens: int,
    cost_per_call: float | None = None,
    input_cost_per_1k: float | None = None,
    output_cost_per_1k: float | None = None,
    model: str | None = None,
) -> float:
    """Return USD cost for a single call using fixed cost_per_call or model token rates."""
    if cost_per_call is not None:
        return float(cost_per_call)
    in_rate, out_rate = resolve_token_rates(model, input_cost_per_1k, output_cost_per_1k)
    return (prompt_tokens / 1000.0) * in_rate + (completion_tokens / 1000.0) * out_rate
