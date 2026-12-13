"""Thread-safe telemetry store backed by Redis or local JSON fallback."""

from __future__ import annotations

import json
import os
import socket
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from guardwrap.pii import LeakFinding

try:
    import redis  # type: ignore
except ImportError:  # pragma: no cover
    redis = None  # type: ignore

import tempfile

MAX_LEAK_EVENTS = 100
MAX_HISTORY_POINTS = 30
_LOCK = threading.Lock()


def port_open(host: str, port: int, timeout: float = 0.4) -> bool:
    """Return True if a TCP service is reachable on host:port."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _writable_data_dir() -> Path:
    """Return ~/.guardwrap when writable, otherwise a temp directory fallback."""
    home_dir = Path.home() / ".guardwrap"
    try:
        home_dir.mkdir(parents=True, exist_ok=True)
        probe = home_dir / ".write_probe"
        probe.touch()
        probe.unlink()
        return home_dir
    except OSError:
        fallback = Path(tempfile.gettempdir()) / "guardwrap"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def default_state_path() -> Path:
    custom = os.getenv("GUARDWRAP_STATE_FILE")
    if custom:
        return Path(custom)
    return _writable_data_dir() / "metrics.json"


class LocalMetricsStore:
    """Zero-dependency JSON store compatible with Redis string key-value semantics."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _read(self) -> dict[str, str]:
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _write(self, data: dict[str, str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def get(self, key: str) -> str | None:
        with _LOCK:
            return self._read().get(key)

    def set(self, key: str, value: str) -> None:
        with _LOCK:
            data = self._read()
            data[key] = value
            self._write(data)

    def incr(self, key: str) -> int:
        return self.incrby(key, 1)

    def incrby(self, key: str, amount: int) -> int:
        with _LOCK:
            data = self._read()
            value = int(data.get(key, 0)) + amount
            data[key] = str(value)
            self._write(data)
            return value

    def incrbyfloat(self, key: str, amount: float) -> float:
        with _LOCK:
            data = self._read()
            value = float(data.get(key, 0.0)) + amount
            data[key] = str(round(value, 8))
            self._write(data)
            return value

    def clear_guardwrap(self) -> None:
        with _LOCK:
            data = {k: v for k, v in self._read().items() if not k.startswith("gw:")}
            self._write(data)


def create_store() -> Any:
    """Connect to Redis if installed and reachable, else use LocalMetricsStore."""
    if redis is not None:
        host = os.getenv("REDIS_HOST", "localhost")
        port = int(os.getenv("REDIS_PORT", "6379"))
        if port_open(host, port):
            client = redis.Redis(host=host, port=port, decode_responses=True)
            try:
                client.ping()
                return client
            except Exception:
                pass
    return LocalMetricsStore(default_state_path())


def record_leak_findings(
    store: Any,
    findings: list[LeakFinding],
    function_name: str,
) -> None:
    """Increment PII counts and append sanitized leak previews (no raw secrets)."""
    if not findings:
        return

    store.incrby("gw:pii_blocked", len(findings))

    raw_by_type = store.get("gw:pii_by_type")
    try:
        by_type: dict[str, int] = json.loads(raw_by_type) if raw_by_type else {}
    except json.JSONDecodeError:
        by_type = {}

    raw_events = store.get("gw:leaked_events")
    try:
        events: list[dict[str, str]] = json.loads(raw_events) if raw_events else []
    except json.JSONDecodeError:
        events = []

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for item in findings:
        by_type[item.pii_type] = int(by_type.get(item.pii_type, 0)) + 1
        events.insert(
            0,
            {
                "timestamp": now,
                "function": function_name,
                "type": item.pii_type,
                "preview": item.preview,
                "action": "REDACTED",
            },
        )

    store.set("gw:pii_by_type", json.dumps(by_type))
    store.set("gw:leaked_events", json.dumps(events[:MAX_LEAK_EVENTS]))


def append_history_point(store: Any, event_kind: str) -> None:
    """Append a cumulative telemetry snapshot for dashboard trend graphs."""
    raw_hist = store.get("gw:history")
    try:
        history: list[dict[str, Any]] = json.loads(raw_hist) if raw_hist else []
    except json.JSONDecodeError:
        history = []

    history.append(
        {
            "step": int(store.get("gw:total_requests") or len(history) + 1),
            "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S"),
            "event": event_kind,
            "used_tokens": int(store.get("gw:used_tokens") or 0),
            "saved_tokens": int(store.get("gw:saved_tokens") or 0),
            "spend_usd": round(float(store.get("gw:spend_usd") or 0.0), 6),
            "money_saved_usd": round(float(store.get("gw:money_saved_usd") or 0.0), 6),
            "pii_blocked": int(store.get("gw:pii_blocked") or 0),
        }
    )
    store.set("gw:history", json.dumps(history[-MAX_HISTORY_POINTS:]))


def read_metrics(store: Any) -> dict[str, Any]:
    """Return all GuardWrap telemetry metrics as a structured dict."""
    raw_by_type = store.get("gw:pii_by_type")
    try:
        pii_by_type = json.loads(raw_by_type) if raw_by_type else {}
    except json.JSONDecodeError:
        pii_by_type = {}

    raw_events = store.get("gw:leaked_events")
    try:
        leaked_events = json.loads(raw_events) if raw_events else []
    except json.JSONDecodeError:
        leaked_events = []

    raw_hist = store.get("gw:history")
    try:
        history = json.loads(raw_hist) if raw_hist else []
    except json.JSONDecodeError:
        history = []

    return {
        "total_requests": int(store.get("gw:total_requests") or 0),
        "llm_calls": int(store.get("gw:llm_calls") or 0),
        "cache_hits": int(store.get("gw:cache_hits") or 0),
        "pii_blocked": int(store.get("gw:pii_blocked") or 0),
        "pii_by_type": pii_by_type,
        "leaked_events": leaked_events,
        "history": history,
        "used_tokens": int(store.get("gw:used_tokens") or 0),
        "prompt_tokens": int(store.get("gw:prompt_tokens") or 0),
        "completion_tokens": int(store.get("gw:completion_tokens") or 0),
        "saved_tokens": int(store.get("gw:saved_tokens") or 0),
        "fallbacks_used": int(store.get("gw:fallbacks_used") or 0),
        "blocked_by_budget": int(store.get("gw:blocked_by_budget") or 0),
        "spend_usd": float(store.get("gw:spend_usd") or 0.0),
        "money_saved_usd": float(store.get("gw:money_saved_usd") or 0.0),
        "store_backend": "local" if isinstance(store, LocalMetricsStore) else "redis",
    }


def clear_metrics(store: Any) -> None:
    """Remove all GuardWrap telemetry keys from Redis or LocalMetricsStore."""
    if isinstance(store, LocalMetricsStore):
        store.clear_guardwrap()
    else:
        keys = list(store.scan_iter("gw:*"))
        if keys:
            store.delete(*keys)
