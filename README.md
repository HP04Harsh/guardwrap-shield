# GuardWrap (`@shield`)

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![PyPI Coming Soon](https://img.shields.io/badge/PyPI-Coming%20Soon-F59E0B?style=flat-square&logo=pypi&logoColor=white)](https://github.com/HP04Harsh/guardwrap-shield)
[![License: MIT](https://img.shields.io/badge/License-MIT-059669?style=flat-square)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/Core%20Dependencies-Zero-0284C7?style=flat-square)](pyproject.toml)
[![Semantic Cache](https://img.shields.io/badge/Semantic%20Cache-Redis%20%7C%20Qdrant%20%7C%20Local-7C3AED?style=flat-square)](guardwrap/cache.py)

**GuardWrap** is a lightweight, 1-line `@shield` Python decorator that protects production AI functions with **pre-LLM secret redaction**, **semantic caching**, **automatic LLM fallback**, and **hard dollar-budget kill switches** — backed by a zero-dependency live dashboard showing **real** telemetry.

---

## Why Use GuardWrap?

| Problem in AI Apps | How `@shield` Protects You | Cost & Savings Rate |
| :--- | :--- | :--- |
| **Sensitive Data Leaks** (credit cards, API keys, passwords, emails, phones) | Strips & masks secrets **before** the prompt ever leaves your app | **0 raw secrets** leaked to external LLM APIs |
| **Paying Twice for Similar Prompts** | **Semantic Cache** matches meaning and returns saved answers instantly | **Up to 100% savings** (`$0.00` and `0` LLM tokens on cache hits) |
| **API Crashes / Rate Limits** | **Automatic Fallback** switches to backup models/functions seamlessly | **Zero downtime** when a primary provider fails |
| **Runaway Token Bills** | **Budget Kill Switch** halts execution the instant `budget_usd` is reached | **100% hard spend cap** (`BudgetExceededException`) |

**Package Cost:** GuardWrap is **100% free and open-source (MIT)**. It ships with built-in published rates for Groq, OpenAI, Anthropic, and Gemini models so token counts and dollar spend stay accurate.

---

## Live Dashboard Screenshots

### 1. Telemetry Dashboard — Live Metrics, Graphs & Leaked Data Audit Log
> Displays **Leaked Data Blocked** (with category breakdown), **Saved Tokens**, **Used Tokens**, **Cost (USD)**, cumulative **Telemetry Trend Graph** (`Tokens` / `Cost ($)`), **Traffic & Leak Distribution**, and masked **Audit Logs**.

![Dashboard — Shows live metrics, trend graphs, traffic distribution, and masked leaked data audit log](https://raw.githubusercontent.com/HP04Harsh/guardwrap-shield/main/docs/dashboard.png)

### 2. Built-In Docs View — Quick Start, Parameter Reference & CLI Guide
> Accessible right from the left sidebar (`Docs`), giving teams an always-available local reference.

![Docs — Built-in documentation view showing setup, @shield parameters, and CLI commands](https://raw.githubusercontent.com/HP04Harsh/guardwrap-shield/main/docs/docs.png)

---

## Simple Installation

> **PyPI (`pip install guardwrap`) is coming soon.** Right now, install directly from GitHub in seconds.

### Option 1: Install Directly via Git + `pip` (Recommended)
```bash
pip install "git+https://github.com/HP04Harsh/guardwrap-shield.git"
```

### Option 2: Git Only (No `pip` Needed)
Clone the repository and place the `guardwrap` folder next to your Python script:
```powershell
git clone https://github.com/HP04Harsh/guardwrap-shield.git guardwrap_repo
Copy-Item -Recurse .\guardwrap_repo\guardwrap .\guardwrap
```
*(Mac/Linux: `cp -r ./guardwrap_repo/guardwrap ./guardwrap`)*

---

## 5 Practical Examples

### Example 1: Simplest 1-Line Protection (Zero Config)
Protects against leaked secrets and caches repeated/similar prompts automatically with no arguments needed:

```python
from guardwrap import shield

@shield
def ask_ai(prompt: str) -> str:
    return my_llm_call(prompt)

# Secrets like emails, phones, and cards are redacted before my_llm_call runs
reply = ask_ai("Reset account for alice@example.com, phone 9876543210")
```

### Example 2: Hard Dollar-Budget Kill Switch + Automatic Fallback
Stops spending at `$2.00` and routes failures to a backup model automatically:

```python
from guardwrap import BudgetExceededException, shield

def backup_model(prompt: str) -> str:
    return call_local_llama(prompt)

@shield(budget_usd=2.00, fallback=backup_model)
def primary_model(prompt: str) -> str:
    return call_primary_llm(prompt)

try:
    print(primary_model("Summarize quarterly earnings"))
except BudgetExceededException as err:
    print("Blocked by budget limit:", err)
```

### Example 3: Accurate Model-Aware Cost Tracking (Groq, OpenAI, etc.)
Pass `model=` so GuardWrap uses the exact published per-1k token rates (or pass custom `input_cost_per_1k` / `output_cost_per_1k`):

```python
from guardwrap import get_metrics, shield

@shield(budget_usd=5.00, model="llama-3.3-70b-versatile", cache_threshold=0.85)
def ask_groq(prompt: str) -> str:
    resp = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.choices[0].message.content

print(ask_groq("What is semantic caching?"))
print(get_metrics())  # Shows exact used_tokens, saved_tokens, spend_usd, pii_blocked
```

### Example 4: Async Functions & Chat `messages` Support
Works out of the box on `async def` functions and OpenAI/Groq `messages=[...]` lists:

```python
import asyncio
from guardwrap import shield

@shield(budget_usd=3.00, model="gpt-4o-mini")
async def chat_async(*, messages: list[dict]) -> str:
    resp = await async_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
    )
    return resp.choices[0].message.content

asyncio.run(
    chat_async(messages=[{"role": "user", "content": "Card 4242-4242-4242-4242 failed"}])
)
```

### Example 5: Custom Sensitive Patterns & Cache Backends (Redis / Qdrant / Local)
Add your own domain-specific redaction regexes (e.g. employee IDs) and choose a cache backend:

```python
from guardwrap import shield

@shield(
    budget_usd=10.00,
    cache_backend="redis",  # "auto", "qdrant", "redis", or "local"
    extra_pii={"EMP_ID": r"EMP-\d{6}"},
)
def internal_assistant(prompt: str) -> str:
    return call_company_llm(prompt)
```

---

## `@shield` Parameters Reference

| Parameter | Type | Default | Meaning & Behavior |
| :--- | :--- | :--- | :--- |
| `budget_usd` | `float \| None` | `None` | Maximum cumulative USD spend allowed. Raises `BudgetExceededException` once reached. |
| `fallback` | `Callable \| Sequence \| None` | `None` | Backup function (or list of functions tried in order) if the primary function raises an error. |
| `model` | `str \| None` | `None` | Model name (e.g. `"llama-3.3-70b-versatile"`, `"gpt-4o"`) for automatic token cost lookup. |
| `cost_per_call` | `float \| None` | `None` | Fixed USD cost per LLM call. Overrides token-based pricing when set. |
| `input_cost_per_1k` | `float \| None` | `None` | Custom USD rate per 1,000 prompt/input tokens. |
| `output_cost_per_1k` | `float \| None` | `None` | Custom USD rate per 1,000 completion/output tokens. |
| `cache_threshold` | `float` | `0.85` | Cosine similarity score (`0.0`–`1.0`) required to return a cached semantic match. |
| `cache` | `bool` | `True` | Enable or disable semantic caching (`False` skips cache lookup/store). |
| `cache_backend` | `str` | `"auto"` | `"auto"` (Qdrant → Redis → Local), `"qdrant"`, `"redis"`, or `"local"`. |
| `redact` | `bool` | `True` | Automatically mask sensitive data before calling the wrapped function or cache. |
| `extra_pii` | `dict \| None` | `None` | Extra `{LABEL: regex}` rules added on top of built-in PII & secret patterns. |

---

## Sensitive Data Intercepted Automatically

GuardWrap detects and masks these categories **before** prompts leave your app (audit logs keep only masked previews like `****-****-****-4242`):

- **Payment Cards (`CREDIT_CARD`):** Visa, Mastercard, Amex, Discover, RuPay (Luhn-checksum validated to avoid false positives)
- **API Keys & Tokens (`API_KEY`):** Groq (`gsk_...`), OpenAI (`sk-...`), Anthropic (`sk-ant-...`), GitHub (`ghp_...`, `github_pat_...`), AWS (`AKIA...`), Google (`AIza...`), Stripe, Slack, HuggingFace, and `Bearer` headers
- **Credentials & Secrets (`SECRET`, `JWT`, `DB_URI`, `PRIVATE_KEY`):** Inline `password=`, `secret=`, `token=`, JWTs, database URIs (`postgres://user:pass@...`), and PEM private keys
- **Personal & Network Info (`EMAIL`, `PHONE`, `SSN`, `PAN`, `ID`, `IP_ADDRESS`):** Emails, international/10-digit phones, US SSNs, Indian PANs, 12-digit IDs, and IPv4 addresses

---

## Built-In Model Pricing Table (USD per 1K Tokens)

| Model | Input / 1K | Output / 1K |
| :--- | :--- | :--- |
| `llama-3.3-70b-versatile` | `$0.00059` | `$0.00079` |
| `llama-3.1-8b-instant` | `$0.00005` | `$0.00008` |
| `mixtral-8x7b-32768` | `$0.00024` | `$0.00024` |
| `gpt-4o` | `$0.00250` | `$0.01000` |
| `gpt-4o-mini` | `$0.00015` | `$0.00060` |
| `claude-3-5-sonnet` | `$0.00300` | `$0.01500` |
| `gemini-2.5-flash` | `$0.00015` | `$0.00060` |

*(Full list in [guardwrap/tokens.py](guardwrap/tokens.py). Returning an SDK response object with `.usage` and `.model` automatically extracts exact provider token counts and model rates.)*

---

## CLI & Dashboard Commands

```bash
python -m guardwrap dashboard   # Launch the live white web dashboard (http://127.0.0.1:8765)
python -m guardwrap stats       # Print leaked data, saved tokens, used tokens, and cost
python -m guardwrap reset       # Clear stored metrics (add --cache to clear semantic cache)
```

### Optional Redis & Qdrant Infrastructure
Run `docker compose up -d` using [docker-compose.yml](docker-compose.yml) to enable Redis (`6379`) and Qdrant (`6333`). When unavailable, GuardWrap runs cleanly with zero setup using `~/.guardwrap/`.

---

## Contributors

- **Harsh Pardhi ([@HP04Harsh](https://github.com/HP04Harsh))** — `harshpardhi477@gmail.com`

[![Contributors](https://contrib.rocks/image?repo=HP04Harsh/guardwrap-shield)](https://github.com/HP04Harsh/guardwrap-shield/graphs/contributors)
