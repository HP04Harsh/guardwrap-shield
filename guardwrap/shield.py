"""Core @shield decorator implementing PII redaction, caching, fallback, and budget kill switch."""

from __future__ import annotations

import functools
import inspect
import os
import re
from typing import Any, Callable, Mapping, Sequence

from guardwrap.cache import (
    CacheHit,
    qdrant_lookup,
    qdrant_store,
    try_redis_cache,
)
from guardwrap.metrics import append_history_point, record_leak_findings
from guardwrap.pii import LeakFinding, redact_pii
from guardwrap.tokens import (
    compute_call_cost,
    count_tokens,
    extract_model_name,
    extract_usage,
)


class BudgetExceededException(Exception):
    """Raised when cumulative LLM spend reaches or exceeds the configured budget."""


# Alias with standard Error suffix for callers expecting BudgetExceededError.
BudgetExceededError = BudgetExceededException


def _resolve_budget(budget_usd: float | None) -> float | None:
    if budget_usd is not None:
        return float(budget_usd)
    env_val = os.getenv("GUARDWRAP_BUDGET_USD")
    if env_val:
        try:
            return float(env_val)
        except ValueError:
            return None
    return None


def _sanitize_value(
    value: Any,
    extra_pii: Mapping[str, str | re.Pattern[str]] | None = None,
) -> tuple[Any, list[LeakFinding]]:
    if isinstance(value, str):
        return redact_pii(value, extra_patterns=extra_pii)
    if isinstance(value, list):
        findings: list[LeakFinding] = []
        cleaned_list: list[Any] = []
        for item in value:
            if isinstance(item, dict) and isinstance(item.get("content"), str):
                clean_content, item_findings = redact_pii(
                    item["content"], extra_patterns=extra_pii
                )
                findings.extend(item_findings)
                cleaned_list.append({**item, "content": clean_content})
            else:
                cleaned_list.append(item)
        return cleaned_list, findings
    return value, []


def _extract_and_sanitize(
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
    do_redact: bool,
    extra_pii: Mapping[str, str | re.Pattern[str]] | None = None,
) -> tuple[str | None, tuple[Any, ...], dict[str, Any], list[LeakFinding]]:
    """Locate the prompt or messages input, redact PII if enabled, and return cache text."""
    findings: list[LeakFinding] = []

    if args and isinstance(args[0], str):
        raw = args[0]
        clean, found = redact_pii(raw, extra_patterns=extra_pii) if do_redact else (raw, [])
        findings.extend(found)
        return clean, (clean, *args[1:]), kwargs, findings

    for key in ("prompt", "query", "text", "messages"):
        if key in kwargs:
            raw_val = kwargs[key]
            if do_redact:
                clean_val, found = _sanitize_value(raw_val, extra_pii=extra_pii)
                findings.extend(found)
            else:
                clean_val = raw_val
            updated_kwargs = dict(kwargs)
            updated_kwargs[key] = clean_val
            cache_text = (
                clean_val
                if isinstance(clean_val, str)
                else "\n".join(
                    str(m.get("content", ""))
                    for m in clean_val
                    if isinstance(m, dict)
                )
                if isinstance(clean_val, list)
                else str(clean_val)
            )
            return cache_text, args, updated_kwargs, findings

    return None, args, kwargs, findings


def _lookup_cache(
    cache_text: str,
    threshold: float,
    backend: str,
) -> tuple[CacheHit | None, list[float], str]:
    import guardwrap

    if backend in ("auto", "qdrant"):
        qdrant = guardwrap._get_qdrant()
        if qdrant is not None:
            embedder = guardwrap._get_embedder()
            hit, vector = qdrant_lookup(qdrant, embedder, cache_text, threshold)
            return hit, vector, "qdrant"

    if backend in ("auto", "redis"):
        redis_cache = try_redis_cache()
        if redis_cache is not None:
            hit, vector = redis_cache.lookup(cache_text, threshold)
            return hit, vector, "redis"

    local_cache = guardwrap._get_local_cache()
    hit, vector = local_cache.lookup(cache_text, threshold)
    return hit, vector, "local"


def _store_cache(
    cache_text: str,
    response: Any,
    vector: list[float],
    response_tokens: int,
    active_backend: str,
) -> None:
    import guardwrap

    if active_backend == "qdrant":
        qdrant = guardwrap._get_qdrant()
        if qdrant is not None:
            qdrant_store(qdrant, cache_text, response, vector, response_tokens)
            return

    if active_backend == "redis":
        redis_cache = try_redis_cache()
        if redis_cache is not None:
            redis_cache.store(cache_text, response, vector, response_tokens)
            return

    guardwrap._get_local_cache().store(cache_text, response, vector, response_tokens)


def _normalize_fallbacks(
    fallback: Callable[..., Any] | Sequence[Callable[..., Any]] | None,
) -> list[Callable[..., Any]]:
    if fallback is None:
        return []
    if callable(fallback):
        return [fallback]
    return list(fallback)


def shield(
    func_or_budget: Callable[..., Any] | float | None = None,
    fallback: Callable[..., Any] | Sequence[Callable[..., Any]] | None = None,
    cost_per_call: float | None = None,
    cache_threshold: float = 0.85,
    *,
    budget_usd: float | None = None,
    model: str | None = None,
    input_cost_per_1k: float | None = None,
    output_cost_per_1k: float | None = None,
    cache: bool = True,
    redact: bool = True,
    extra_pii: Mapping[str, str | re.Pattern[str]] | None = None,
    cache_backend: str = "auto",
) -> Any:
    """Protect an AI function with PII redaction, semantic caching, fallback, and budget kill switch.

    Can be used directly as ``@shield`` or configured via ``@shield(budget_usd=5.0, ...)``.
    Supports both synchronous and ``async def`` functions.
    """
    target_func: Callable[..., Any] | None = None
    if callable(func_or_budget):
        target_func = func_or_budget
    elif func_or_budget is not None and budget_usd is None:
        budget_usd = float(func_or_budget)

    fallbacks = _normalize_fallbacks(fallback)
    limit = _resolve_budget(budget_usd)

    def _prepare(func_name: str, args: tuple[Any, ...], kwargs: dict[str, Any]):
        import guardwrap

        store = guardwrap._get_store()
        store.incr("gw:total_requests")

        # Step 1: Hard Dollar-Budget Kill Switch
        if limit is not None:
            current_spend = float(store.get("gw:spend_usd") or 0.0)
            if round(current_spend, 8) >= round(limit, 8):
                store.incr("gw:blocked_by_budget")
                append_history_point(store, "budget_block")
                raise BudgetExceededException(
                    f"GuardWrap Kill Switch: spend ${current_spend:.4f} reached budget ${limit:.4f}."
                )

        # Step 2: Pre-LLM PII Redaction & Safe Leak Logging
        cache_text, call_args, call_kwargs, findings = _extract_and_sanitize(
            args, kwargs, do_redact=redact, extra_pii=extra_pii
        )
        if findings:
            record_leak_findings(store, findings, func_name)

        # Step 3: Semantic Cache Lookup
        vector: list[float] = []
        active_backend = "local"
        if cache and cache_text is not None:
            hit, vector, active_backend = _lookup_cache(
                cache_text, cache_threshold, cache_backend
            )
            if hit is not None:
                p_tokens = count_tokens(cache_text)
                c_tokens = hit.response_tokens or count_tokens(hit.response)
                saved_tokens = p_tokens + c_tokens
                saved_usd = compute_call_cost(
                    p_tokens,
                    c_tokens,
                    cost_per_call=cost_per_call,
                    input_cost_per_1k=input_cost_per_1k,
                    output_cost_per_1k=output_cost_per_1k,
                    model=model,
                )
                store.incr("gw:cache_hits")
                store.incrby("gw:saved_tokens", saved_tokens)
                store.incrbyfloat("gw:money_saved_usd", saved_usd)
                append_history_point(store, "cache_hit")
                return store, True, hit.response, cache_text, call_args, call_kwargs, vector, active_backend

        store.incr("gw:llm_calls")
        return store, False, None, cache_text, call_args, call_kwargs, vector, active_backend

    def _finalize(
        store: Any,
        cache_text: str | None,
        response: Any,
        vector: list[float],
        active_backend: str,
        used_fallback: bool = False,
    ) -> Any:
        usage = extract_usage(response)
        if usage is not None:
            p_tokens, c_tokens = usage
        else:
            p_tokens = count_tokens(cache_text) if cache_text is not None else 0
            c_tokens = count_tokens(response)

        resolved_model = model or extract_model_name(response)
        total_tokens = p_tokens + c_tokens
        call_cost = compute_call_cost(
            p_tokens,
            c_tokens,
            cost_per_call=cost_per_call,
            input_cost_per_1k=input_cost_per_1k,
            output_cost_per_1k=output_cost_per_1k,
            model=resolved_model,
        )

        if cache and cache_text is not None:
            _store_cache(cache_text, response, vector, c_tokens, active_backend)

        store.incrby("gw:prompt_tokens", p_tokens)
        store.incrby("gw:completion_tokens", c_tokens)
        store.incrby("gw:used_tokens", total_tokens)
        store.incrbyfloat("gw:spend_usd", call_cost)
        append_history_point(store, "fallback" if used_fallback else "llm_call")
        return response

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                (
                    store,
                    is_hit,
                    cached_resp,
                    cache_text,
                    call_args,
                    call_kwargs,
                    vector,
                    active_backend,
                ) = _prepare(func.__name__, args, kwargs)
                if is_hit:
                    return cached_resp

                used_fallback = False
                try:
                    response = await func(*call_args, **call_kwargs)
                except Exception as primary_err:
                    if not fallbacks:
                        raise
                    used_fallback = True
                    response = None
                    last_err: Exception = primary_err
                    for fb in fallbacks:
                        store.incr("gw:fallbacks_used")
                        try:
                            if inspect.iscoroutinefunction(fb):
                                response = await fb(*call_args, **call_kwargs)
                            else:
                                response = fb(*call_args, **call_kwargs)
                            break
                        except Exception as fb_err:
                            last_err = fb_err
                    else:
                        raise last_err

                return _finalize(
                    store, cache_text, response, vector, active_backend, used_fallback
                )

            return async_wrapper

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            (
                store,
                is_hit,
                cached_resp,
                cache_text,
                call_args,
                call_kwargs,
                vector,
                active_backend,
            ) = _prepare(func.__name__, args, kwargs)
            if is_hit:
                return cached_resp

            used_fallback = False
            try:
                response = func(*call_args, **call_kwargs)
            except Exception as primary_err:
                if not fallbacks:
                    raise
                used_fallback = True
                response = None
                last_err: Exception = primary_err
                for fb in fallbacks:
                    store.incr("gw:fallbacks_used")
                    try:
                        response = fb(*call_args, **call_kwargs)
                        break
                    except Exception as fb_err:
                        last_err = fb_err
                else:
                    raise last_err

            return _finalize(
                store, cache_text, response, vector, active_backend, used_fallback
            )

        return sync_wrapper

    if target_func is not None:
        return decorator(target_func)
    return decorator
