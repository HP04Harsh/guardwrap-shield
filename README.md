# GuardWrap (`@shield`)

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-emerald.svg)](LICENSE)

**Protect your AI app in 1 line of Python.**  
GuardWrap sits in front of your AI calls (Groq, OpenAI, Gemini, Claude, or any custom function) to block leaked secrets, cut repeat token bills, prevent crashes, and stop runaway spending — with a clean live dashboard showing **real** data (never mock data).

---

## Why Use GuardWrap?

| Problem in AI Apps | How GuardWrap Fixes It | Cost / Savings Impact |
| :--- | :--- | :--- |
| **Users paste private data** (credit cards, API keys, passwords, emails, phones) | **Automatic Redaction** strips secrets *before* they leave your server | **Zero leaked secrets** sent to third-party AI APIs |
| **Same or similar questions asked again** | **Semantic Cache** recognizes similar prompts and returns the saved answer | **Up to 100% savings** (`$0.00` & `0` LLM tokens on cache hits) |
| **Primary AI model crashes or times out** | **Automatic Fallback** switches to your backup model seamlessly | **Zero downtime** for your users |
| **Bug or loop runs up a huge AI bill** | **Hard Dollar Kill Switch** stops calls the moment your budget limit is hit | **100% predictable spending** |

**Package Cost / Rate:** GuardWrap itself is **100% free and open-source (MIT License)** with **zero required external dependencies**. It includes built-in published token rates for popular models (Groq Llama 3.3/3.1, OpenAI GPT-4o/4o-mini, Claude, Gemini) or lets you pass your own custom rate.

---

## Live Dashboard Preview

> Pure white UI with a clean **Dashboard** & **Docs** sidebar, live trend graphs, traffic/leak charts, and masked audit logs — showing **100% real live calls** (starts at zero until your code runs).

![GuardWrap Telemetry Dashboard](https://raw.githubusercontent.com/HP04Harsh/guardwrap-shield/main/docs/dashboard.png)

![GuardWrap Built-In Docs](https://raw.githubusercontent.com/HP04Harsh/guardwrap-shield/main/docs/docs.png)

---

## Easy Setup (GitHub Only — No PyPI Needed)

### Option A: Using Git Only (No `pip` needed for GuardWrap)
Run these two commands inside your project folder (where your `main.py` lives):

```powershell
git clone https://github.com/HP04Harsh/guardwrap-shield.git guardwrap_repo
Copy-Item -Recurse .\guardwrap_repo\guardwrap .\guardwrap
```

*(On Mac/Linux, use `cp -r ./guardwrap_repo/guardwrap ./guardwrap`.)*

### Option B: Install Directly from GitHub with `pip`
```bash
pip install "git+https://github.com/HP04Harsh/guardwrap-shield.git"
```

---

## Simple Examples

### 1. Simplest 1-Line Protection
Add `@shield` above any AI function:

```python
from guardwrap import shield

@shield
def ask_ai(prompt: str) -> str:
    return my_llm_call(prompt)
```

### 2. Full Example with Groq + `.env` (Budget + Fallback + Exact Pricing)
Create `.env`:
```env
GROQ_API_KEY="gsk_your_real_groq_key"
GROQ_MODEL="llama-3.3-70b-versatile"
```

Create `main.py`:
```python
import os
import groq
from dotenv import load_dotenv
from guardwrap import BudgetExceededException, get_metrics, shield

load_dotenv()
client = groq.Client(api_key=os.getenv("GROQ_API_KEY"))
MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")


def backup_ai(prompt: str) -> str:
    resp = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.choices[0].message.content


@shield(budget_usd=2.00, model=MODEL, fallback=backup_ai, cache_threshold=0.85)
def ask_ai(prompt: str) -> str:
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.choices[0].message.content


if __name__ == "__main__":
    try:
        print(ask_ai("Explain cloud computing. My email is user@example.com"))
        print("\nLive Stats:", get_metrics())
    except BudgetExceededException as err:
        print("Budget limit reached:", err)
```

Run your app and open the live white dashboard:
```bash
python main.py
python -m guardwrap dashboard
```

---

## What Sensitive Data Does GuardWrap Catch?

Before any prompt reaches an AI model, GuardWrap automatically masks:
- **Payment Cards:** Credit & debit cards (validated with Luhn checksum — random numbers are ignored)
- **API Keys & Tokens:** Groq (`gsk_...`), OpenAI (`sk-...`), Anthropic (`sk-ant-...`), GitHub (`ghp_...`), AWS (`AKIA...`), Google (`AIza...`), Stripe, Slack, HuggingFace, and `Bearer` tokens
- **Passwords & Secrets:** Inline values like `password=...`, `secret=...`, `token=...`, JWTs, database URLs (`postgres://user:pass@...`), and private keys
- **Personal Info & IDs:** Emails, phone numbers, US SSNs, Indian PANs, 12-digit IDs, IPv4 addresses, plus any custom regex you pass via `extra_pii={"EMP_ID": r"EMP-\d+"}`

---

## Useful Commands

```bash
python -m guardwrap dashboard   # Open the white web dashboard (http://127.0.0.1:8765)
python -m guardwrap stats       # Print live stats in your terminal
python -m guardwrap reset       # Clear stored metrics (add --cache to also clear cached answers)
```

### Optional Production Backends (Redis & Qdrant)
If Redis (`REDIS_HOST`, `REDIS_PORT=6379`) or Qdrant (`QDRANT_HOST`, `QDRANT_PORT=6333`) is running (for example via `docker compose up -d`), GuardWrap uses them automatically. Otherwise, it works out of the box using local storage (`~/.guardwrap/`).

---

## Contributors

- **Harsh Pardhi ([@HP04Harsh](https://github.com/HP04Harsh))** — `harshpardhi477@gmail.com`

[![Contributors](https://contrib.rocks/image?repo=HP04Harsh/guardwrap-shield)](https://github.com/HP04Harsh/guardwrap-shield/graphs/contributors)
