"""Zero-dependency built-in white web dashboard for live GuardWrap telemetry."""

from __future__ import annotations

import json
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from guardwrap import get_metrics, reset_state

_DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>GuardWrap Dashboard</title>
  <style>
    :root {
      --bg: #f8fafc;
      --surface: #ffffff;
      --surface-subtle: #f1f5f9;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #64748b;
      --green: #059669;
      --green-soft: #ecfdf5;
      --blue: #0284c7;
      --blue-soft: #f0f9ff;
      --amber: #d97706;
      --amber-soft: #fffbeb;
      --red: #e11d48;
      --red-soft: #fff1f2;
      --violet: #7c3aed;
      --shadow: 0 1px 3px rgba(15, 23, 42, 0.06), 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    .app-shell {
      display: flex;
      min-height: 100vh;
    }
    .sidebar {
      width: 232px;
      flex-shrink: 0;
      background: var(--surface);
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      padding: 20px 14px;
      position: sticky;
      top: 0;
      height: 100vh;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 4px 8px 18px;
      border-bottom: 1px solid var(--border);
    }
    .logo {
      width: 34px;
      height: 34px;
      border-radius: 9px;
      background: var(--green-soft);
      border: 1px solid #a7f3d0;
      color: var(--green);
      display: grid;
      place-items: center;
      font-weight: 800;
      font-size: 16px;
    }
    .brand-title {
      font-size: 15px;
      font-weight: 700;
      letter-spacing: -0.01em;
    }
    .brand-sub {
      font-size: 11px;
      color: var(--muted);
    }
    .nav {
      display: flex;
      flex-direction: column;
      gap: 4px;
      margin-top: 16px;
    }
    .nav-btn {
      display: flex;
      align-items: center;
      gap: 10px;
      width: 100%;
      text-align: left;
      padding: 10px 12px;
      border-radius: 9px;
      border: 1px solid transparent;
      background: transparent;
      color: var(--muted);
      font-size: 13.5px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .nav-btn:hover {
      background: var(--surface-subtle);
      color: var(--text);
    }
    .nav-btn.active {
      background: var(--green-soft);
      color: var(--green);
      border-color: #a7f3d0;
    }
    .sidebar-footer {
      padding-top: 14px;
      border-top: 1px solid var(--border);
    }
    .pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      padding: 5px 10px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--muted);
      font-weight: 500;
    }
    .dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: var(--amber);
    }
    .dot.redis { background: var(--green); }

    .main-wrap {
      flex: 1;
      min-width: 0;
      display: flex;
      flex-direction: column;
    }
    .topbar {
      background: rgba(255, 255, 255, 0.92);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
      padding: 14px 28px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      position: sticky;
      top: 0;
      z-index: 10;
    }
    .page-title {
      margin: 0;
      font-size: 18px;
      font-weight: 700;
      letter-spacing: -0.01em;
    }
    .page-sub {
      font-size: 12px;
      color: var(--muted);
    }
    .actions {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    button.btn {
      cursor: pointer;
      border-radius: 8px;
      padding: 7px 13px;
      font-size: 12.5px;
      font-weight: 600;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      transition: all 0.15s ease;
    }
    button.btn:hover { background: var(--surface-subtle); }
    button.btn.danger {
      color: var(--red);
      border-color: #fecdd3;
      background: var(--red-soft);
    }
    button.btn.danger:hover { background: #ffe4e6; }

    .content {
      padding: 24px 28px 48px;
      max-width: 1200px;
      width: 100%;
    }
    .grid-4 {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 16px;
    }
    .grid-charts {
      display: grid;
      grid-template-columns: 1.5fr 1fr;
      gap: 16px;
      margin-top: 18px;
    }
    @media (max-width: 960px) {
      .app-shell { flex-direction: column; }
      .sidebar {
        width: 100%;
        height: auto;
        position: static;
        flex-direction: row;
        align-items: center;
        padding: 12px 16px;
      }
      .brand { border-bottom: none; padding: 0; }
      .nav { flex-direction: row; margin-top: 0; }
      .sidebar-footer { display: none; }
      .grid-charts { grid-template-columns: 1fr; }
    }
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px 20px;
      box-shadow: var(--shadow);
    }
    .card-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 10px;
    }
    .card-title {
      font-size: 11.5px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
      margin: 0;
    }
    .kpi-icon {
      width: 30px;
      height: 30px;
      border-radius: 8px;
      display: grid;
      place-items: center;
      font-size: 13px;
      font-weight: 700;
    }
    .metric {
      font-size: 29px;
      font-weight: 800;
      letter-spacing: -0.025em;
      margin: 2px 0 0;
    }
    .metric-sub {
      margin-top: 6px;
      font-size: 12px;
      color: var(--muted);
    }
    .green { color: var(--green); }
    .blue { color: var(--blue); }
    .amber { color: var(--amber); }

    .badges {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: 10px;
    }
    .badge {
      font-size: 11px;
      font-weight: 600;
      padding: 2px 8px;
      border-radius: 6px;
      background: var(--surface-subtle);
      border: 1px solid var(--border);
      color: var(--text);
    }
    .badge.ok {
      background: var(--green-soft);
      border-color: #a7f3d0;
      color: var(--green);
    }
    .badge.warn {
      background: var(--amber-soft);
      border-color: #fde68a;
      color: var(--amber);
    }
    .seg-tabs {
      display: inline-flex;
      background: var(--surface-subtle);
      padding: 3px;
      border-radius: 8px;
      border: 1px solid var(--border);
    }
    .seg-tab {
      border: none;
      background: transparent;
      padding: 4px 10px;
      font-size: 11.5px;
      font-weight: 600;
      color: var(--muted);
      border-radius: 6px;
      cursor: pointer;
    }
    .seg-tab.active {
      background: var(--surface);
      color: var(--text);
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
    }
    .chart-box {
      width: 100%;
      margin-top: 8px;
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
      font-size: 12px;
      color: var(--muted);
      margin-top: 10px;
    }
    .legend span { display: inline-flex; align-items: center; gap: 6px; }
    .swatch { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }

    .donut-wrap {
      display: flex;
      align-items: center;
      gap: 20px;
      flex-wrap: wrap;
      margin-top: 8px;
    }
    .mini-bars {
      margin-top: 16px;
      padding-top: 14px;
      border-top: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .mini-row {
      display: grid;
      grid-template-columns: 104px 1fr 34px;
      align-items: center;
      gap: 10px;
      font-size: 12px;
    }
    .mini-track {
      height: 8px;
      background: var(--surface-subtle);
      border-radius: 999px;
      overflow: hidden;
    }
    .mini-fill {
      height: 100%;
      border-radius: 999px;
      background: var(--amber);
      transition: width 0.3s ease;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 12.5px;
      margin-top: 8px;
    }
    th, td {
      text-align: left;
      padding: 10px 12px;
      border-bottom: 1px solid var(--border);
    }
    th {
      color: var(--muted);
      font-weight: 600;
      font-size: 11.5px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      background: var(--bg);
    }
    code {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      background: var(--surface-subtle);
      border: 1px solid var(--border);
      padding: 2px 6px;
      border-radius: 5px;
      font-size: 12px;
      color: #0f172a;
    }
    pre {
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 9px;
      padding: 14px;
      font-size: 12.5px;
      overflow-x: auto;
      margin: 10px 0 0;
      color: #0f172a;
      line-height: 1.55;
    }
    .empty {
      color: var(--muted);
      font-size: 13px;
      padding: 22px 0;
      text-align: center;
    }
    .docs-grid {
      display: grid;
      gap: 16px;
    }
    .docs-h {
      margin: 0 0 6px;
      font-size: 15px;
      font-weight: 700;
      color: var(--text);
    }
    .docs-p {
      margin: 0 0 8px;
      font-size: 13.5px;
      color: #334155;
    }
    .hidden { display: none !important; }
  </style>
</head>
<body>
  <div class="app-shell">
    <!-- Sidebar: Dashboard & Docs -->
    <aside class="sidebar">
      <div>
        <div class="brand">
          <div class="logo">@</div>
          <div>
            <div class="brand-title">GuardWrap</div>
            <div class="brand-sub">AI Firewall &amp; Cache</div>
          </div>
        </div>
        <nav class="nav" aria-label="Sidebar">
          <button id="nav-dashboard" class="nav-btn active" onclick="switchView('dashboard')">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="3" width="7" height="9" rx="1"></rect>
              <rect x="14" y="3" width="7" height="5" rx="1"></rect>
              <rect x="14" y="12" width="7" height="9" rx="1"></rect>
              <rect x="3" y="16" width="7" height="5" rx="1"></rect>
            </svg>
            Dashboard
          </button>
          <button id="nav-docs" class="nav-btn" onclick="switchView('docs')">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path>
              <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path>
            </svg>
            Docs
          </button>
        </nav>
      </div>
      <div class="sidebar-footer">
        <span class="pill" style="width:100%; justify-content:center;">
          <span id="store-dot" class="dot"></span>
          <span id="store-label">Local Store</span>
        </span>
      </div>
    </aside>

    <!-- Main Workspace -->
    <div class="main-wrap">
      <header class="topbar">
        <div>
          <h1 id="topbar-title" class="page-title">Telemetry Dashboard</h1>
          <div id="topbar-sub" class="page-sub">Live metrics from your @shield-protected AI functions (zero mock data)</div>
        </div>
        <div class="actions">
          <label class="pill" style="cursor:pointer;">
            <input id="auto-refresh" type="checkbox" checked />
            Auto-refresh
          </label>
          <button class="btn" onclick="fetchMetrics()">Refresh</button>
          <button class="btn danger" onclick="resetMetrics()">Reset</button>
        </div>
      </header>

      <!-- VIEW 1: DASHBOARD -->
      <main id="view-dashboard" class="content">
        <!-- 4 Core KPI Cards -->
        <section class="grid-4">
          <div class="card">
            <div class="card-header">
              <p class="card-title">Leaked Data Blocked</p>
              <span class="kpi-icon" style="background:var(--amber-soft); color:var(--amber);">PII</span>
            </div>
            <p id="pii-blocked" class="metric amber">0</p>
            <div class="metric-sub">Sensitive values redacted pre-LLM</div>
            <div id="pii-badges" class="badges"></div>
          </div>

          <div class="card">
            <div class="card-header">
              <p class="card-title">Saved Tokens</p>
              <span class="kpi-icon" style="background:var(--green-soft); color:var(--green);">⚡</span>
            </div>
            <p id="saved-tokens" class="metric green">0</p>
            <div id="cache-sub" class="metric-sub">0 cache hits (0.0% hit rate)</div>
          </div>

          <div class="card">
            <div class="card-header">
              <p class="card-title">Used Tokens</p>
              <span class="kpi-icon" style="background:var(--blue-soft); color:var(--blue);">↗</span>
            </div>
            <p id="used-tokens" class="metric blue">0</p>
            <div id="token-split" class="metric-sub">0 prompt · 0 completion</div>
          </div>

          <div class="card">
            <div class="card-header">
              <p class="card-title">Cost (USD)</p>
              <span class="kpi-icon" style="background:#f1f5f9; color:#0f172a;">$</span>
            </div>
            <p id="spend-usd" class="metric">$0.0000</p>
            <div id="cost-sub" class="metric-sub">Saved $0.0000 · 0 budget kills</div>
          </div>
        </section>

        <!-- Graphs Row -->
        <section class="grid-charts">
          <div class="card">
            <div class="card-header">
              <div>
                <p class="card-title">Telemetry Trend Graph</p>
                <div class="metric-sub" style="margin-top:2px;">Live cumulative progression across your real AI calls</div>
              </div>
              <div class="seg-tabs">
                <button id="tab-tokens" class="seg-tab active" onclick="setChartMode('tokens')">Tokens</button>
                <button id="tab-cost" class="seg-tab" onclick="setChartMode('cost')">Cost ($)</button>
              </div>
            </div>
            <div id="trend-chart" class="chart-box"></div>
            <div id="trend-legend" class="legend"></div>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <p class="card-title">Traffic &amp; Leak Distribution</p>
                <div class="metric-sub" style="margin-top:2px;">Request routing and intercepted data types</div>
              </div>
            </div>
            <div class="donut-wrap">
              <div id="donut-chart"></div>
              <div id="donut-legend" class="legend" style="flex-direction:column; gap:7px; margin-top:0;"></div>
            </div>
            <div id="pii-bar-chart" class="mini-bars"></div>
          </div>
        </section>

        <!-- Leaked Data Audit Log -->
        <section class="card" style="margin-top:18px;">
          <div class="card-header">
            <div>
              <p class="card-title">Leaked Data Audit Log (Masked Previews Only)</p>
              <div class="metric-sub" style="margin-top:2px;">Intercepted before leaving your app. Raw secrets are never stored.</div>
            </div>
            <span id="status-pill" class="badge ok hidden"></span>
          </div>
          <div id="leaks-container"></div>
        </section>
      </main>

      <!-- VIEW 2: DOCS -->
      <main id="view-docs" class="content hidden">
        <div class="docs-grid">
          <section class="card">
            <h2 class="docs-h">1. Why GuardWrap? (Free &amp; Open Source)</h2>
            <p class="docs-p">
              AI apps often accidentally send user secrets (credit cards, API keys, passwords, emails, phones) to external LLMs, pay repeatedly for similar questions, crash when an API drops, or burn through budgets. GuardWrap stops all four with <b>1 line of Python</b> — <b>$0 cost / MIT License</b>, saving up to 100% on repeated queries via semantic caching.
            </p>
          </section>

          <section class="card">
            <h2 class="docs-h">2. Install from GitHub (No PyPI Needed)</h2>
            <p class="docs-p">Clone the repository into your project and copy the <code>guardwrap</code> folder next to your Python script:</p>
            <pre>git clone https://github.com/HP04Harsh/guardwrap-shield.git guardwrap_repo
Copy-Item -Recurse .\guardwrap_repo\guardwrap .\guardwrap</pre>
            <p class="docs-p" style="margin-top:10px;">Or if you prefer installing from GitHub in one command:</p>
            <pre>pip install "git+https://github.com/HP04Harsh/guardwrap-shield.git"</pre>
          </section>

          <section class="card">
            <h2 class="docs-h">3. Simple 1-Line Example (Works with Groq, OpenAI, etc.)</h2>
            <pre>from guardwrap import shield

@shield(budget_usd=5.00, model="llama-3.3-70b-versatile", fallback=backup_fn)
def ask_ai(prompt: str) -&gt; str:
    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.choices[0].message.content</pre>
            <p class="docs-p" style="margin-top:10px;">
              Passing <code>model="..."</code> (or returning the full SDK response object) enables exact published token pricing for Groq, OpenAI, Anthropic, and Gemini models. You can also pass custom <code>input_cost_per_1k</code> and <code>output_cost_per_1k</code>.
            </p>
          </section>

          <section class="card">
            <h2 class="docs-h">4. Sensitive Data Protected Automatically</h2>
            <p class="docs-p">
              Intercepts <code>CREDIT_CARD</code> (Luhn-validated), <code>API_KEY</code> (Groq <code>gsk_</code>, OpenAI <code>sk-</code>, GitHub, AWS, Google, Stripe, Slack, HuggingFace, Bearer tokens), <code>SECRET</code> (<code>password=</code>, <code>token=</code>), <code>JWT</code>, <code>DB_URI</code>, <code>PRIVATE_KEY</code>, <code>EMAIL</code>, <code>PHONE</code>, <code>SSN</code>, <code>PAN</code>, <code>ID</code> (12-digit), <code>IP_ADDRESS</code>, plus custom <code>extra_pii</code> regexes.
            </p>
          </section>

          <section class="card">
            <h2 class="docs-h">5. CLI Commands</h2>
            <pre>python -m guardwrap dashboard   # Start this live dashboard (http://127.0.0.1:8765)
python -m guardwrap stats       # Print leaked data, saved tokens, used tokens, and cost
python -m guardwrap reset       # Clear stored metrics (add --cache to clear cache)</pre>
          </section>
        </div>
      </main>
    </div>
  </div>

  <script>
    let latestMetrics = null;
    let chartMode = "tokens";

    function switchView(view) {
      const isDash = view === "dashboard";
      document.getElementById("view-dashboard").classList.toggle("hidden", !isDash);
      document.getElementById("view-docs").classList.toggle("hidden", isDash);
      document.getElementById("nav-dashboard").classList.toggle("active", isDash);
      document.getElementById("nav-docs").classList.toggle("active", !isDash);
      document.getElementById("topbar-title").textContent = isDash ? "Telemetry Dashboard" : "Documentation";
      document.getElementById("topbar-sub").textContent = isDash
        ? "Live metrics from your @shield-protected AI functions (zero mock data)"
        : "Why GuardWrap, GitHub install, simple examples, and supported secrets";
    }

    function setChartMode(mode) {
      chartMode = mode;
      document.getElementById("tab-tokens").classList.toggle("active", mode === "tokens");
      document.getElementById("tab-cost").classList.toggle("active", mode === "cost");
      if (latestMetrics) renderTrendChart(latestMetrics);
    }

    function fmtNum(n) {
      return Number(n || 0).toLocaleString();
    }

    function escapeHtml(s) {
      return String(s)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;");
    }

    function renderTrendChart(m) {
      const box = document.getElementById("trend-chart");
      const legend = document.getElementById("trend-legend");
      let hist = Array.isArray(m.history) ? m.history.slice() : [];

      if (!hist.length && (m.total_requests > 0)) {
        hist = [{
          step: 1,
          used_tokens: m.used_tokens || 0,
          saved_tokens: m.saved_tokens || 0,
          spend_usd: m.spend_usd || 0,
          money_saved_usd: m.money_saved_usd || 0
        }];
      }

      if (!hist.length) {
        box.innerHTML = `<div class="empty">No live requests yet. Run your Python script decorated with <code>@shield</code> to see real graphs.</div>`;
        legend.innerHTML = "";
        return;
      }

      const points = [{
        step: 0,
        used_tokens: 0,
        saved_tokens: 0,
        spend_usd: 0,
        money_saved_usd: 0
      }, ...hist];

      const isTokens = chartMode === "tokens";
      const s1Key = isTokens ? "saved_tokens" : "money_saved_usd";
      const s2Key = isTokens ? "used_tokens" : "spend_usd";
      const s1Label = isTokens ? "Saved Tokens" : "Saved ($)";
      const s2Label = isTokens ? "Used Tokens" : "Spent ($)";
      const s1Color = "#059669";
      const s2Color = "#0284c7";

      const maxVal = Math.max(
        ...points.map(p => Math.max(Number(p[s1Key] || 0), Number(p[s2Key] || 0))),
        isTokens ? 10 : 0.001
      );

      const W = 600, H = 210, padL = 56, padR = 16, padT = 16, padB = 28;
      const plotW = W - padL - padR;
      const plotH = H - padT - padB;
      const n = points.length;
      const xAt = i => padL + (i / Math.max(n - 1, 1)) * plotW;
      const yAt = v => padT + plotH - (Number(v || 0) / maxVal) * plotH;

      const gridLines = [0, 0.25, 0.5, 0.75, 1].map(frac => {
        const val = maxVal * frac;
        const y = yAt(val);
        const label = isTokens ? Math.round(val).toLocaleString() : "$" + val.toFixed(4);
        return `
          <line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="3 3" />
          <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="#64748b">${label}</text>
        `;
      }).join("");

      const pathFor = key => points.map((p, i) => `${i === 0 ? "M" : "L"}${xAt(i).toFixed(1)},${yAt(p[key]).toFixed(1)}`).join(" ");
      const areaFor = key => `${pathFor(key)} L${xAt(n - 1).toFixed(1)},${(padT + plotH).toFixed(1)} L${xAt(0).toFixed(1)},${(padT + plotH).toFixed(1)} Z`;

      const dotsFor = (key, color) => points.slice(1).map((p, idx) => {
        const i = idx + 1;
        return `<circle cx="${xAt(i).toFixed(1)}" cy="${yAt(p[key]).toFixed(1)}" r="3.8" fill="#ffffff" stroke="${color}" stroke-width="2.2" />`;
      }).join("");

      const xLabels = points.map((p, i) => {
        if (n > 8 && i % 2 !== 0 && i !== n - 1) return "";
        return `<text x="${xAt(i).toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="10.5" fill="#64748b">#${p.step}</text>`;
      }).join("");

      box.innerHTML = `
        <svg viewBox="0 0 ${W} ${H}" style="width:100%; height:auto; display:block;">
          ${gridLines}
          <path d="${areaFor(s1Key)}" fill="${s1Color}" fill-opacity="0.10" />
          <path d="${areaFor(s2Key)}" fill="${s2Color}" fill-opacity="0.10" />
          <path d="${pathFor(s1Key)}" fill="none" stroke="${s1Color}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />
          <path d="${pathFor(s2Key)}" fill="none" stroke="${s2Color}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />
          ${dotsFor(s1Key, s1Color)}
          ${dotsFor(s2Key, s2Color)}
          ${xLabels}
        </svg>
      `;

      const last = points[points.length - 1];
      const v1 = isTokens ? fmtNum(last[s1Key]) : "$" + Number(last[s1Key]).toFixed(4);
      const v2 = isTokens ? fmtNum(last[s2Key]) : "$" + Number(last[s2Key]).toFixed(4);
      legend.innerHTML = `
        <span><i class="swatch" style="background:${s1Color}"></i>${s1Label}: <b>${v1}</b></span>
        <span><i class="swatch" style="background:${s2Color}"></i>${s2Label}: <b>${v2}</b></span>
      `;
    }

    function renderDonutAndPiiBars(m) {
      const hits = Number(m.cache_hits || 0);
      const llm = Number(m.llm_calls || 0);
      const fb = Number(m.fallbacks_used || 0);
      const kills = Number(m.blocked_by_budget || 0);
      const primaryOk = Math.max(0, llm - fb);

      const segments = [
        { label: "Cache Hits", value: hits, color: "#059669" },
        { label: "Primary LLM", value: primaryOk, color: "#0284c7" },
        { label: "Fallbacks", value: fb, color: "#7c3aed" },
        { label: "Budget Kills", value: kills, color: "#e11d48" }
      ];
      const total = segments.reduce((acc, s) => acc + s.value, 0);

      const R = 46, C = 2 * Math.PI * R;
      let offset = 0;
      const arcs = total === 0
        ? `<circle cx="60" cy="60" r="${R}" fill="none" stroke="#e2e8f0" stroke-width="14" />`
        : segments.filter(s => s.value > 0).map(s => {
            const len = (s.value / total) * C;
            const seg = `<circle cx="60" cy="60" r="${R}" fill="none" stroke="${s.color}" stroke-width="14" stroke-dasharray="${len.toFixed(2)} ${C.toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 60 60)" />`;
            offset += len;
            return seg;
          }).join("");

      document.getElementById("donut-chart").innerHTML = `
        <svg width="120" height="120" viewBox="0 0 120 120">
          ${arcs}
          <text x="60" y="57" text-anchor="middle" font-size="18" font-weight="800" fill="#0f172a">${fmtNum(m.total_requests)}</text>
          <text x="60" y="72" text-anchor="middle" font-size="10" fill="#64748b">REQUESTS</text>
        </svg>
      `;

      document.getElementById("donut-legend").innerHTML = segments.map(s => `
        <span><i class="swatch" style="background:${s.color}"></i>${s.label}: <b>${fmtNum(s.value)}</b></span>
      `).join("");

      const byType = m.pii_by_type || {};
      const entries = Object.entries(byType);
      const piiBox = document.getElementById("pii-bar-chart");
      if (!entries.length) {
        piiBox.innerHTML = `<div class="metric-sub">No leaked data detected yet.</div>`;
      } else {
        const maxPii = Math.max(...entries.map(([, v]) => Number(v)), 1);
        piiBox.innerHTML = entries.map(([k, v]) => `
          <div class="mini-row">
            <span style="font-weight:600; color:#334155;">${escapeHtml(k)}</span>
            <div class="mini-track"><div class="mini-fill" style="width:${(Number(v) / maxPii) * 100}%"></div></div>
            <span style="text-align:right; font-weight:700;">${fmtNum(v)}</span>
          </div>
        `).join("");
      }
    }

    function render(m) {
      latestMetrics = m;
      document.getElementById("pii-blocked").textContent = fmtNum(m.pii_blocked);
      document.getElementById("saved-tokens").textContent = fmtNum(m.saved_tokens);
      document.getElementById("used-tokens").textContent = fmtNum(m.used_tokens);
      document.getElementById("spend-usd").textContent = "$" + Number(m.spend_usd || 0).toFixed(4);

      const totalReq = Number(m.total_requests || 0);
      const hits = Number(m.cache_hits || 0);
      const hitRate = totalReq > 0 ? ((hits / totalReq) * 100).toFixed(1) : "0.0";
      document.getElementById("cache-sub").textContent =
        `${fmtNum(hits)} cache hits (${hitRate}% of ${fmtNum(totalReq)} requests)`;
      document.getElementById("token-split").textContent =
        `${fmtNum(m.prompt_tokens)} prompt · ${fmtNum(m.completion_tokens)} completion`;
      document.getElementById("cost-sub").textContent =
        `Saved $${Number(m.money_saved_usd || 0).toFixed(4)} · ${fmtNum(m.blocked_by_budget)} budget kills`;

      const dot = document.getElementById("store-dot");
      const label = document.getElementById("store-label");
      if (m.store_backend === "redis") {
        dot.classList.add("redis");
        label.textContent = "Redis Live";
      } else {
        dot.classList.remove("redis");
        label.textContent = "Local Store";
      }

      const badges = document.getElementById("pii-badges");
      const byType = m.pii_by_type || {};
      const keys = Object.keys(byType);
      badges.innerHTML = keys.length
        ? keys.map(k => `<span class="badge warn">${escapeHtml(k)}: ${fmtNum(byType[k])}</span>`).join("")
        : `<span class="badge">Clean — no leaks</span>`;

      renderTrendChart(m);
      renderDonutAndPiiBars(m);

      const leaks = m.leaked_events || [];
      const container = document.getElementById("leaks-container");
      if (!leaks.length) {
        container.innerHTML = `<div class="empty">No leaked data recorded yet. Run your <code>@shield</code>-protected function to see real audit logs.</div>`;
      } else {
        container.innerHTML = `
          <table>
            <thead>
              <tr>
                <th>Time (UTC)</th>
                <th>Function</th>
                <th>Leak Type</th>
                <th>Masked Preview</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              ${leaks.slice(0, 25).map(e => `
                <tr>
                  <td style="color:var(--muted);">${escapeHtml(e.timestamp || "")}</td>
                  <td><code>${escapeHtml(e.function || "")}</code></td>
                  <td><span class="badge warn">${escapeHtml(e.type || "")}</span></td>
                  <td><code>${escapeHtml(e.preview || "")}</code></td>
                  <td><span class="badge ok">${escapeHtml(e.action || "REDACTED")}</span></td>
                </tr>
              `).join("")}
            </tbody>
          </table>`;
      }
    }

    async function fetchMetrics() {
      const res = await fetch("/api/metrics", { cache: "no-store" });
      if (res.ok) render(await res.json());
    }

    async function resetMetrics() {
      const res = await fetch("/api/reset", { method: "POST" });
      if (res.ok) {
        const pill = document.getElementById("status-pill");
        pill.textContent = "Metrics & cache cleared";
        pill.classList.remove("hidden");
        render(await res.json());
      }
    }

    fetchMetrics();
    setInterval(() => {
      if (document.getElementById("auto-refresh").checked) fetchMetrics();
    }, 2000);
  </script>
</body>
</html>
"""


class _DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, payload: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path in ("/", "/index.html"):
            body = _DASHBOARD_HTML.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/api/metrics":
            self._send_json(get_metrics())
            return
        self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        if self.path == "/api/reset":
            reset_state(clear_cache=True)
            self._send_json(get_metrics())
            return
        self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)


def serve_dashboard(
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
) -> None:
    """Start the built-in GuardWrap dashboard HTTP server."""
    server = ThreadingHTTPServer((host, port), _DashboardHandler)
    url = f"http://{host}:{port}"
    print(f"GuardWrap dashboard running at {url} (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down GuardWrap dashboard.")
    finally:
        server.server_close()
