# GuardWrap (`@shield`)

A simple, 1-line `@shield` Python decorator that protects production AI functions with:

- **Pre-LLM PII Redaction:** Masks emails, phone numbers, API keys, SSNs, credit cards, and 12-digit IDs before prompts leave your app, while logging safe masked previews.
- **Semantic Caching (Redis / Qdrant / Local):** Caches semantically similar prompts using Qdrant + FastEmbed, Redis, or a zero-dependency local cosine-similarity cache.
- **Automatic LLM Fallback:** Seamlessly routes failed primary calls to one or more fallback functions/models.
- **Hard Dollar-Budget Kill Switch:** Halts calls with `BudgetExceededException` once cumulative spend reaches `budget_usd`.
- **Built-in Telemetry Dashboard:** Shows **leaked data**, **saved tokens**, **used tokens**, and **cost** with one command (`guardwrap dashboard`).

## Installation

Zero-dependency install (works immediately with local semantic cache and JSON telemetry):

```bash
pip install guardwrap
```

With Redis, Qdrant + FastEmbed, and `tiktoken` token counting:

```bash
pip install "guardwrap[full]"
```

## Quick Start (1-Line `@shield`)

Zero-config protection:

```python
from guardwrap import shield

@shield
def ask_ai(prompt: str) -> str:
    return call_openai(prompt)
```

Production protection with budget kill switch & automatic fallback (sync or `async def`):

```python
from guardwrap import shield

def llama_fallback(prompt: str) -> str:
    return f"[Llama Fallback] {prompt}"

@shield(budget_usd=5.00, fallback=llama_fallback, cache_threshold=0.85)
def call_openai(prompt: str) -> str:
    return f"[OpenAI] {prompt}"
```

## Simple Built-In Dashboard & CLI

Launch the web dashboard directly after `pip install guardwrap`:

```bash
guardwrap dashboard
```

Other helpful CLI commands:

```bash
guardwrap demo     # Run a self-contained demo to populate telemetry
guardwrap stats    # Print leaked data, saved tokens, used tokens, and cost in terminal
guardwrap reset    # Reset telemetry (add --cache to clear semantic cache)
```

## Redis & Qdrant Infrastructure (Optional)

- **With Docker:** Run `docker compose up -d` to start Redis (`6379`) and Qdrant (`6333`).
- **Zero-Docker Mode:** If Redis or Qdrant servers are unreachable, GuardWrap automatically stores metrics in `~/.guardwrap/metrics.json` and cache locally.

## Publishing to PyPI (`pip`)

1. Update `[project.urls]` and `name` (if needed) in `pyproject.toml`.
2. Build source and wheel distributions:
   ```bash
   python -m build
   python -m twine check dist/*
   ```
3. Test on TestPyPI (recommended):
   ```bash
   python -m twine upload --repository testpypi dist/*
   ```
4. Publish to PyPI:
   ```bash
   python -m twine upload dist/*
   ```
