"""Token counting and dollar-cost estimation utilities."""

from __future__ import annotations

import json
from typing import Any

try:
    import tiktoken  # type: ignore
except ImportError:  # pragma: no cover
    tiktoken = None  # type: ignore

_ENCODING: Any = None


def _get_encoding() -> Any:
    global _ENCODING
    if _ENCODING is None and tiktoken is not None:
        try:
            _ENCODING = tiktoken.get_encoding("cl100k_base")
        except Exception:
            _ENCODING = False
    return _ENCODING if _ENCODING is not False else None


def count_tokens(text: Any) -> int:
    """Count tokens using tiktoken if available, otherwise a fast 4-char heuristic."""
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
    return max(1, (len(text) + 3) // 4)


def extract_usage(response: Any) -> tuple[int, int] | None:
    """Extract (prompt_tokens, completion_tokens) from OpenAI/Anthropic/dict responses."""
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


def compute_call_cost(
    prompt_tokens: int,
    completion_tokens: int,
    cost_per_call: float | None = None,
    input_cost_per_1k: float = 0.0025,
    output_cost_per_1k: float = 0.010,
) -> float:
    """Return USD cost for a single call using fixed cost_per_call or token rates."""
    if cost_per_call is not None:
        return float(cost_per_call)
    return (
        (prompt_tokens / 1000.0) * input_cost_per_1k
        + (completion_tokens / 1000.0) * output_cost_per_1k
    )
