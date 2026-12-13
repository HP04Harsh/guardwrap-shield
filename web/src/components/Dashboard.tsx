"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Cpu,
  Database,
  DollarSign,
  LogOut,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Zap,
} from "lucide-react";
import type { PublicUser } from "@/lib/auth";
import type { GuardWrapMetrics } from "@/lib/metrics";

const USD_TO_INR = 84;

interface DashboardProps {
  user: PublicUser;
  onLogout: () => void;
}

const EMPTY_METRICS: GuardWrapMetrics = {
  total_requests: 0,
  llm_calls: 0,
  cache_hits: 0,
  pii_blocked: 0,
  pii_by_type: {},
  leaked_events: [],
  used_tokens: 0,
  prompt_tokens: 0,
  completion_tokens: 0,
  saved_tokens: 0,
  fallbacks_used: 0,
  blocked_by_budget: 0,
  spend_usd: 0,
  money_saved_usd: 0,
};

export default function Dashboard({ user, onLogout }: DashboardProps) {
  const [metrics, setMetrics] = useState<GuardWrapMetrics>(EMPTY_METRICS);
  const [source, setSource] = useState<"redis" | "local">("local");
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [loading, setLoading] = useState(false);
  const [simulating, setSimulating] = useState(false);
  const [simOutput, setSimOutput] = useState<string | null>(null);
  const [simError, setSimError] = useState<string | null>(null);

  const fetchMetrics = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch("/api/metrics", { cache: "no-store" });
      if (res.status === 401) {
        onLogout();
        return;
      }
      if (res.ok) {
        const data = await res.json();
        setMetrics(data.metrics);
        setSource(data.source);
      }
    } finally {
      setLoading(false);
    }
  }, [onLogout]);

  useEffect(() => {
    fetchMetrics();
  }, [fetchMetrics]);

  useEffect(() => {
    if (!autoRefresh) return;
    const id = setInterval(fetchMetrics, 5000);
    return () => clearInterval(id);
  }, [autoRefresh, fetchMetrics]);

  async function handleReset() {
    setLoading(true);
    try {
      const res = await fetch("/api/metrics", { method: "DELETE" });
      if (res.ok) {
        const data = await res.json();
        setMetrics(data.metrics);
        setSource(data.source);
        setSimOutput(null);
        setSimError(null);
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleSimulate() {
    setSimulating(true);
    setSimOutput(null);
    setSimError(null);
    try {
      const res = await fetch("/api/simulate", { method: "POST" });
      const data = await res.json();
      if (!res.ok) {
        setSimError(data.warnings || data.error || "Simulation failed.");
        return;
      }
      setSimOutput(data.output || "Simulation completed.");
      setMetrics(data.metrics);
      setSource(data.source);
    } catch {
      setSimError("Failed to invoke Python simulation.");
    } finally {
      setSimulating(false);
    }
  }

  async function handleLogoutClick() {
    await fetch("/api/auth/logout", { method: "POST" });
    onLogout();
  }

  const spendInr = metrics.spend_usd * USD_TO_INR;
  const savedInr = metrics.money_saved_usd * USD_TO_INR;
  const cacheRatio =
    metrics.total_requests > 0
      ? (metrics.cache_hits / metrics.total_requests) * 100
      : 0;

  const totalHandled = Math.max(metrics.total_requests, 1);
  const cachePct = (metrics.cache_hits / totalHandled) * 100;
  const llmPct = (metrics.llm_calls / totalHandled) * 100;
  const blockedPct = (metrics.blocked_by_budget / totalHandled) * 100;

  return (
    <div className="min-h-screen bg-[#090d16] text-slate-100">
      {/* Top Navigation */}
      <header className="sticky top-0 z-20 border-b border-slate-800/80 bg-[#090d16]/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2.5">
                <h1 className="text-base font-semibold tracking-tight text-white">
                  GuardWrap Console
                </h1>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-900 px-2.5 py-0.5 text-[11px] font-medium text-slate-300">
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      source === "redis" ? "bg-emerald-400" : "bg-amber-400"
                    }`}
                  />
                  {source === "redis" ? "Redis Live" : "Local Store"}
                </span>
              </div>
              <p className="text-xs text-slate-400">
                1 USD = ₹{USD_TO_INR} INR &middot; Signed in as{" "}
                <span className="text-slate-200">{user.name}</span> ({user.email})
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={autoRefresh}
                onChange={(e) => setAutoRefresh(e.target.checked)}
                className="accent-emerald-500"
              />
              Auto-refresh (5s)
            </label>

            <button
              onClick={fetchMetrics}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-800 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh Data
            </button>

            <button
              onClick={handleReset}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-300 transition hover:bg-rose-500/20 disabled:opacity-50"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset All Stats / Kill Switch
            </button>

            <button
              onClick={handleLogoutClick}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:bg-slate-800"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign Out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-6 py-8">
        {/* Dual-Currency Financial Row */}
        <section>
          <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Financial Overview (USD &amp; INR)
          </h2>
          <div className="grid gap-4 md:grid-cols-3">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Total LLM Spend</span>
                <DollarSign className="h-4 w-4 text-sky-400" />
              </div>
              <div className="mt-3 grid grid-cols-2 gap-4">
                <div>
                  <p className="text-[11px] uppercase text-slate-500">USD ($)</p>
                  <p className="mt-0.5 text-2xl font-semibold tracking-tight text-white">
                    ${metrics.spend_usd.toFixed(4)}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] uppercase text-slate-500">INR (₹)</p>
                  <p className="mt-0.5 text-2xl font-semibold tracking-tight text-sky-300">
                    ₹{spendInr.toFixed(2)}
                  </p>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Money Saved by Qdrant</span>
                <Zap className="h-4 w-4 text-emerald-400" />
              </div>
              <div className="mt-3 grid grid-cols-2 gap-4">
                <div>
                  <p className="text-[11px] uppercase text-slate-500">USD ($)</p>
                  <p className="mt-0.5 text-2xl font-semibold tracking-tight text-emerald-400">
                    ${metrics.money_saved_usd.toFixed(4)}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] uppercase text-slate-500">INR (₹)</p>
                  <p className="mt-0.5 text-2xl font-semibold tracking-tight text-emerald-300">
                    ₹{savedInr.toFixed(2)}
                  </p>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Budget Kill-Switch</span>
                <ShieldAlert
                  className={`h-4 w-4 ${
                    metrics.blocked_by_budget > 0 ? "text-rose-400" : "text-emerald-400"
                  }`}
                />
              </div>
              <div className="mt-3 flex items-baseline justify-between">
                <div>
                  <p className="text-[11px] uppercase text-slate-500">Blocked Requests</p>
                  <p className="mt-0.5 text-2xl font-semibold text-white">
                    {metrics.blocked_by_budget}
                  </p>
                </div>
                <span
                  className={`rounded-full px-3 py-1 text-xs font-semibold ${
                    metrics.blocked_by_budget > 0
                      ? "bg-rose-500/15 text-rose-300 border border-rose-500/30"
                      : "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                  }`}
                >
                  {metrics.blocked_by_budget > 0 ? "TRIGGERED" : "ARMED"}
                </span>
              </div>
            </div>
          </div>
        </section>

        {/* 6 Operational KPI Cards */}
        <section>
          <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Tokens, Firewall &amp; Cache Telemetry
          </h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <KpiCard
              label="Saved Tokens"
              value={metrics.saved_tokens.toLocaleString()}
              subtext={`${metrics.cache_hits} cache hits (${cacheRatio.toFixed(1)}% hit ratio)`}
              icon={<Database className="h-4 w-4 text-emerald-400" />}
            />
            <KpiCard
              label="Used Tokens"
              value={metrics.used_tokens.toLocaleString()}
              subtext={`${metrics.prompt_tokens.toLocaleString()} prompt · ${metrics.completion_tokens.toLocaleString()} completion`}
              icon={<Cpu className="h-4 w-4 text-sky-400" />}
            />
            <KpiCard
              label="Leaked Data Blocked"
              value={String(metrics.pii_blocked)}
              subtext={
                Object.keys(metrics.pii_by_type).length > 0
                  ? Object.entries(metrics.pii_by_type)
                      .map(([k, v]) => `${k}: ${v}`)
                      .join(" · ")
                  : "No leaks detected"
              }
              icon={<ShieldCheck className="h-4 w-4 text-amber-400" />}
            />
            <KpiCard
              label="Total Requests"
              value={String(metrics.total_requests)}
              icon={<Activity className="h-4 w-4 text-slate-400" />}
            />
            <KpiCard
              label="Actual LLM Calls"
              value={String(metrics.llm_calls)}
              icon={<Cpu className="h-4 w-4 text-sky-400" />}
            />
            <KpiCard
              label="Fallbacks Triggered"
              value={String(metrics.fallbacks_used)}
              icon={<ShieldAlert className="h-4 w-4 text-violet-400" />}
            />
          </div>
        </section>

        {/* Traffic Breakdown + Simulation Suite */}
        <section className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <h3 className="text-sm font-semibold text-white">Request Routing Breakdown</h3>
            <p className="mt-0.5 text-xs text-slate-400">
              Distribution across Qdrant cache hits, upstream LLM calls, and kill-switch blocks.
            </p>

            <div className="mt-4 h-3 w-full overflow-hidden rounded-full bg-slate-800 flex">
              {metrics.total_requests > 0 && (
                <>
                  <div
                    style={{ width: `${cachePct}%` }}
                    className="bg-emerald-500 transition-all"
                    title={`Cache Hits: ${metrics.cache_hits}`}
                  />
                  <div
                    style={{ width: `${llmPct}%` }}
                    className="bg-sky-500 transition-all"
                    title={`LLM Calls: ${metrics.llm_calls}`}
                  />
                  <div
                    style={{ width: `${blockedPct}%` }}
                    className="bg-rose-500 transition-all"
                    title={`Kill Switch Blocked: ${metrics.blocked_by_budget}`}
                  />
                </>
              )}
            </div>

            <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-300">
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-emerald-500" />
                Cache Hits ({metrics.cache_hits})
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-sky-500" />
                LLM Calls ({metrics.llm_calls})
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-rose-500" />
                Kill Switch ({metrics.blocked_by_budget})
              </span>
            </div>

            <div className="mt-5 overflow-hidden rounded-lg border border-slate-800">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950/70 text-slate-400">
                  <tr>
                    <th className="px-3 py-2 font-medium">Metric Key</th>
                    <th className="px-3 py-2 font-medium text-right">Current Value</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80 bg-slate-900/40 font-mono">
                  {[
                    ["gw:total_requests", metrics.total_requests],
                    ["gw:llm_calls", metrics.llm_calls],
                    ["gw:cache_hits", metrics.cache_hits],
                    ["gw:used_tokens", metrics.used_tokens.toLocaleString()],
                    ["gw:saved_tokens", metrics.saved_tokens.toLocaleString()],
                    ["gw:pii_blocked", metrics.pii_blocked],
                    ["gw:fallbacks_used", metrics.fallbacks_used],
                    ["gw:blocked_by_budget", metrics.blocked_by_budget],
                    ["gw:spend_usd", `$${metrics.spend_usd.toFixed(4)} (₹${spendInr.toFixed(2)})`],
                    [
                      "gw:money_saved_usd",
                      `$${metrics.money_saved_usd.toFixed(4)} (₹${savedInr.toFixed(2)})`,
                    ],
                  ].map(([k, v]) => (
                    <tr key={String(k)}>
                      <td className="px-3 py-2 text-slate-300">{k}</td>
                      <td className="px-3 py-2 text-right text-slate-100">{v}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h3 className="text-sm font-semibold text-white">
                    Live Python @shield Test Suite
                  </h3>
                  <p className="mt-0.5 text-xs text-slate-400">
                    Executes <code className="text-emerald-300">app.py</code> end-to-end (PII
                    redaction, Qdrant semantic cache, fallback, and budget kill switch).
                  </p>
                </div>
                <button
                  onClick={handleSimulate}
                  disabled={simulating}
                  className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
                >
                  <Play className="h-3.5 w-3.5" />
                  {simulating ? "Running..." : "Run 4-Test Suite"}
                </button>
              </div>

              {simError && (
                <pre className="mt-4 max-h-64 overflow-auto rounded-lg border border-rose-500/40 bg-rose-950/30 p-3.5 text-xs text-rose-200 whitespace-pre-wrap font-mono">
                  {simError}
                </pre>
              )}

              {simOutput ? (
                <pre className="mt-4 max-h-64 overflow-auto rounded-lg border border-emerald-500/30 bg-slate-950 p-3.5 text-xs text-emerald-300 whitespace-pre-wrap font-mono">
                  {simOutput}
                </pre>
              ) : (
                !simError && (
                  <div className="mt-4 rounded-lg border border-dashed border-slate-800 bg-slate-950/50 p-6 text-center text-xs text-slate-500">
                    Click &ldquo;Run 4-Test Suite&rdquo; or run{" "}
                    <code className="text-slate-300">python app.py</code> in your terminal to
                    stream live metrics here.
                  </div>
                )
              )}
            </div>
          </div>
        </section>

        {/* Leaked Data Audit Log */}
        <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold text-white">
            Leaked Data Audit Log (Masked Previews)
          </h3>
          <p className="mt-0.5 text-xs text-slate-400">
            Sensitive PII intercepted before reaching upstream LLMs. Raw secrets are never stored.
          </p>
          {metrics.leaked_events.length === 0 ? (
            <div className="mt-4 rounded-lg border border-dashed border-slate-800 bg-slate-950/50 p-5 text-center text-xs text-slate-500">
              No leaked data recorded yet.
            </div>
          ) : (
            <div className="mt-4 overflow-x-auto rounded-lg border border-slate-800">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950/70 text-slate-400">
                  <tr>
                    <th className="px-3 py-2 font-medium">Time (UTC)</th>
                    <th className="px-3 py-2 font-medium">Function</th>
                    <th className="px-3 py-2 font-medium">Type</th>
                    <th className="px-3 py-2 font-medium">Masked Preview</th>
                    <th className="px-3 py-2 font-medium">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80 bg-slate-900/40 font-mono">
                  {metrics.leaked_events.slice(0, 20).map((ev, idx) => (
                    <tr key={`${ev.timestamp}-${idx}`}>
                      <td className="px-3 py-2 text-slate-400">{ev.timestamp}</td>
                      <td className="px-3 py-2 text-slate-200">{ev.function}</td>
                      <td className="px-3 py-2 text-amber-300">{ev.type}</td>
                      <td className="px-3 py-2 text-slate-300">{ev.preview}</td>
                      <td className="px-3 py-2 text-emerald-400">{ev.action}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

function KpiCard({
  label,
  value,
  subtext,
  icon,
}: {
  label: string;
  value: string;
  subtext?: string;
  icon: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex items-center justify-between text-xs font-medium text-slate-400">
        <span>{label}</span>
        {icon}
      </div>
      <p className="mt-2.5 text-2xl font-semibold tracking-tight text-white">{value}</p>
      {subtext && <p className="mt-1 text-xs text-slate-500">{subtext}</p>}
    </div>
  );
}
