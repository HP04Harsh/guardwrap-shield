# GuardWrap (`@shield`)

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-emerald.svg)](LICENSE)

A simple, 1-line `@shield` Python decorator that protects production AI functions with:

- **Pre-LLM PII Redaction:** Masks API keys, emails, SSNs, credit cards, 12-digit IDs, and phone numbers before prompts leave your app, logging only safe masked previews.
- **Semantic Caching (Redis / Qdrant / Local):** Caches semantically similar prompts using Qdrant + FastEmbed, Redis, or a zero-dependency local cosine-similarity cache.
- **Automatic LLM Fallback:** Seamlessly routes failed primary calls to one or more fallback functions/models.
- **Hard Dollar-Budget Kill Switch:** Halts calls with `BudgetExceededException` once cumulative spend reaches `budget_usd`.
- **Built-in Telemetry Dashboard:** Crisp white web UI with trend graphs, traffic/leak charts, **leaked data**, **saved tokens**, **used tokens**, **cost**, and built-in **Docs** (`guardwrap dashboard`).

---

## Dashboard Screenshots

### Telemetry Dashboard (White Theme + Live Graphs)
![GuardWrap Telemetry Dashboard](https://raw.githubusercontent.com/HP04Harsh/guardwrap-/main/docs/dashboard.png)

### Built-In Docs View
![GuardWrap Built-In Docs](https://raw.githubusercontent.com/HP04Harsh/guardwrap-/main/docs/docs.png)

---

## Installation

Zero-dependency install (works immediately with local semantic cache and JSON telemetry):

```bash
pip install guardwrap
```

Install directly from GitHub:

```bash
pip install "git+https://github.com/HP04Harsh/guardwrap-.git"
```

With Redis, Qdrant + FastEmbed, and `tiktoken` token counting:

```bash
pip install "guardwrap[full]"
```

---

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

---

## Built-In Dashboard & CLI

Launch the web dashboard directly after installing:

```bash
guardwrap dashboard
```

Other helpful CLI commands:

```bash
guardwrap demo     # Run a self-contained demo to populate telemetry
guardwrap stats    # Print leaked data, saved tokens, used tokens, and cost in terminal
guardwrap reset    # Reset telemetry (add --cache to clear semantic cache)
```

---

## Redis & Qdrant Infrastructure (Optional)

- **With Docker:** Run `docker compose up -d` to start Redis (`6379`) and Qdrant (`6333`).
- **Zero-Docker Mode:** If Redis or Qdrant servers are unreachable, GuardWrap automatically stores metrics in `~/.guardwrap/metrics.json` and cache locally.

---

## Publishing to PyPI (`pip`)

```bash
python -m build
python -m twine check dist/*
python -m twine upload dist/*
```

---

## Contributors

- **Harsh Pardhi ([@HP04Harsh](https://github.com/HP04Harsh))** — `harshpardhi477@gmail.com`

[![Contributors](https://contrib.rocks/image?repo=HP04Harsh/guardwrap-)](https://github.com/HP04Harsh/guardwrap-/graphs/contributors)
