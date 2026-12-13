"""Semantic caching backends: Qdrant (+FastEmbed), Redis, and zero-dep local fallback."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from guardwrap.metrics import _writable_data_dir, port_open

COLLECTION_NAME = "gw_semantic_cache"
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIM = 384
_LOCAL_DIM = 256
_WORD_RE = re.compile(r"[a-z0-9]+")
_CACHE_LOCK = threading.Lock()

try:
    from fastembed import TextEmbedding  # type: ignore
    from qdrant_client import QdrantClient  # type: ignore
    from qdrant_client.models import Distance, PointStruct, VectorParams  # type: ignore

    _HAS_QDRANT = True
except ImportError:  # pragma: no cover
    TextEmbedding = None  # type: ignore
    QdrantClient = None  # type: ignore
    Distance = PointStruct = VectorParams = None  # type: ignore
    _HAS_QDRANT = False

try:
    import redis  # type: ignore
except ImportError:  # pragma: no cover
    redis = None  # type: ignore


@dataclass(frozen=True)
class CacheHit:
    response: Any
    score: float
    response_tokens: int


def _lightweight_embed(text: str, dim: int = _LOCAL_DIM) -> list[float]:
    """Deterministic zero-dependency word + char-trigram embedding vector."""
    vec = [0.0] * dim
    tokens = _WORD_RE.findall(text.lower())
    features = list(tokens)
    for tok in tokens:
        if len(tok) >= 3:
            features.extend(tok[i : i + 3] for i in range(len(tok) - 2))

    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0.0:
        vec = [v / norm for v in vec]
    return vec


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _default_cache_file() -> Path:
    custom = os.getenv("GUARDWRAP_CACHE_FILE")
    if custom:
        return Path(custom)
    return _writable_data_dir() / "cache.json"


class LocalVectorCache:
    """Zero-dependency JSON cosine-similarity semantic cache."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or _default_cache_file()
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _read(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def _write(self, items: list[dict[str, Any]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(items), encoding="utf-8")

    def lookup(
        self, prompt: str, threshold: float, embedder: Any = None
    ) -> tuple[CacheHit | None, list[float]]:
        vector = _embed_text(prompt, embedder)
        with _CACHE_LOCK:
            items = self._read()
        best_score = -1.0
        best_item: dict[str, Any] | None = None
        for item in items:
            vec = item.get("vector")
            if not isinstance(vec, list) or len(vec) != len(vector):
                continue
            score = _cosine(vector, vec)
            if score > best_score:
                best_score = score
                best_item = item

        if best_item is not None and best_score >= threshold:
            return (
                CacheHit(
                    response=best_item["response"],
                    score=best_score,
                    response_tokens=int(best_item.get("response_tokens", 0)),
                ),
                vector,
            )
        return None, vector

    def store(
        self,
        prompt: str,
        response: Any,
        vector: list[float],
        response_tokens: int = 0,
    ) -> None:
        entry = {
            "id": str(uuid.uuid4()),
            "prompt": prompt,
            "response": response,
            "response_tokens": response_tokens,
            "vector": vector,
        }
        try:
            json.dumps(entry)
        except TypeError:
            # Skip caching non-JSON-serializable custom SDK response objects.
            return
        with _CACHE_LOCK:
            items = self._read()
            items.append(entry)
            # Keep cache bounded so local JSON stays fast
            self._write(items[-500:])

    def clear(self) -> None:
        with _CACHE_LOCK:
            if self.path.exists():
                self.path.unlink()


class RedisSemanticCache:
    """Semantic cache stored in Redis hashes with cosine similarity matching."""

    REDIS_KEY = "gw:semantic_cache"

    def __init__(self, client: Any) -> None:
        self.client = client

    def lookup(
        self, prompt: str, threshold: float, embedder: Any = None
    ) -> tuple[CacheHit | None, list[float]]:
        vector = _embed_text(prompt, embedder)
        raw_items = self.client.hvals(self.REDIS_KEY)
        best_score = -1.0
        best_item: dict[str, Any] | None = None
        for raw in raw_items:
            try:
                item = json.loads(raw)
            except Exception:
                continue
            vec = item.get("vector")
            if not isinstance(vec, list) or len(vec) != len(vector):
                continue
            score = _cosine(vector, vec)
            if score > best_score:
                best_score = score
                best_item = item

        if best_item is not None and best_score >= threshold:
            return (
                CacheHit(
                    response=best_item["response"],
                    score=best_score,
                    response_tokens=int(best_item.get("response_tokens", 0)),
                ),
                vector,
            )
        return None, vector

    def store(
        self,
        prompt: str,
        response: Any,
        vector: list[float],
        response_tokens: int = 0,
    ) -> None:
        try:
            payload = json.dumps(
                {
                    "prompt": prompt,
                    "response": response,
                    "response_tokens": response_tokens,
                    "vector": vector,
                }
            )
        except TypeError:
            return
        entry_id = str(uuid.uuid4())
        self.client.hset(self.REDIS_KEY, entry_id, payload)

    def clear(self) -> None:
        self.client.delete(self.REDIS_KEY)


def _embed_text(text: str, embedder: Any = None) -> list[float]:
    if embedder is not None:
        return next(embedder.embed([text])).tolist()
    return _lightweight_embed(text)


def ensure_qdrant_collection(client: Any) -> None:
    try:
        client.get_collection(COLLECTION_NAME)
    except Exception:
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
        )


def create_qdrant_client() -> Any:
    if not _HAS_QDRANT:
        return None
    host = os.getenv("QDRANT_HOST", "localhost")
    port = int(os.getenv("QDRANT_PORT", "6333"))
    if port_open(host, port):
        client = QdrantClient(host=host, port=port)
    else:
        custom_qdrant = os.getenv("GUARDWRAP_QDRANT_PATH")
        local_dir = Path(custom_qdrant) if custom_qdrant else _writable_data_dir() / "qdrant"
        local_dir.mkdir(parents=True, exist_ok=True)
        client = QdrantClient(path=str(local_dir))
    ensure_qdrant_collection(client)
    return client


def create_embedder() -> Any:
    if not _HAS_QDRANT:
        return None
    return TextEmbedding(model_name=EMBEDDING_MODEL)


def qdrant_lookup(
    client: Any,
    embedder: Any,
    prompt: str,
    threshold: float,
) -> tuple[CacheHit | None, list[float]]:
    vector = _embed_text(prompt, embedder)
    result = client.query_points(
        collection_name=COLLECTION_NAME,
        query=vector,
        limit=1,
        with_payload=True,
    )
    if result.points and result.points[0].score >= threshold:
        payload = result.points[0].payload or {}
        return (
            CacheHit(
                response=payload.get("response"),
                score=float(result.points[0].score),
                response_tokens=int(payload.get("response_tokens", 0)),
            ),
            vector,
        )
    return None, vector


def qdrant_store(
    client: Any,
    prompt: str,
    response: Any,
    vector: list[float],
    response_tokens: int = 0,
) -> None:
    client.upsert(
        collection_name=COLLECTION_NAME,
        points=[
            PointStruct(
                id=str(uuid.uuid4()),
                vector=vector,
                payload={
                    "prompt": prompt,
                    "response": response,
                    "response_tokens": response_tokens,
                },
            )
        ],
    )


def try_redis_cache() -> RedisSemanticCache | None:
    if redis is None:
        return None
    host = os.getenv("REDIS_HOST", "localhost")
    port = int(os.getenv("REDIS_PORT", "6379"))
    if not port_open(host, port):
        return None
    client = redis.Redis(host=host, port=port, decode_responses=True)
    try:
        client.ping()
        return RedisSemanticCache(client)
    except Exception:
        return None
