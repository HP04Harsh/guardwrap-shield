"""GuardWrap: A 1-line @shield AI Firewall, Semantic Cache, and Cost Controller."""

from __future__ import annotations

import atexit
from typing import Any

from guardwrap.cache import (
    COLLECTION_NAME,
    LocalVectorCache,
    create_embedder,
    create_qdrant_client,
    ensure_qdrant_collection,
    try_redis_cache,
)
from guardwrap.metrics import clear_metrics, create_store, read_metrics
from guardwrap.pii import redact_pii
from guardwrap.shield import BudgetExceededError, BudgetExceededException, shield

__all__ = [
    "shield",
    "BudgetExceededException",
    "BudgetExceededError",
    "get_metrics",
    "reset_state",
    "redact_pii",
]
__version__ = "0.2.0"

_store_instance: Any = None
_qdrant_client: Any = None
_embedder: Any = None
_local_cache: LocalVectorCache | None = None


@atexit.register
def _close_qdrant() -> None:
    if _qdrant_client is not None:
        try:
            _qdrant_client.close()
        except Exception:
            pass


def _get_store() -> Any:
    global _store_instance
    if _store_instance is None:
        _store_instance = create_store()
    return _store_instance


def _get_qdrant() -> Any:
    global _qdrant_client
    if _qdrant_client is None:
        _qdrant_client = create_qdrant_client()
    return _qdrant_client


def _get_embedder() -> Any:
    global _embedder
    if _embedder is None:
        _embedder = create_embedder()
    return _embedder


def _get_local_cache() -> LocalVectorCache:
    global _local_cache
    if _local_cache is None:
        _local_cache = LocalVectorCache()
    return _local_cache


def _redact_pii(prompt: str) -> tuple[str, int]:
    """Legacy helper returning (cleaned_prompt, redaction_count)."""
    cleaned, findings = redact_pii(prompt)
    return cleaned, len(findings)


def get_metrics() -> dict[str, Any]:
    """Return current GuardWrap telemetry metrics."""
    return read_metrics(_get_store())


def reset_state(clear_cache: bool = False) -> None:
    """Reset GuardWrap metrics and optionally clear cached semantic entries."""
    clear_metrics(_get_store())
    if not clear_cache:
        return

    qdrant = _get_qdrant()
    if qdrant is not None:
        try:
            qdrant.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
        ensure_qdrant_collection(qdrant)

    redis_cache = try_redis_cache()
    if redis_cache is not None:
        try:
            redis_cache.clear()
        except Exception:
            pass

    _get_local_cache().clear()
