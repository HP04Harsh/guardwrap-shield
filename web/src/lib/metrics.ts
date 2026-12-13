import fs from "fs";
import os from "os";
import path from "path";
import { createClient } from "redis";

export interface LeakedEvent {
  timestamp: string;
  function: string;
  type: string;
  preview: string;
  action: string;
}

export interface GuardWrapMetrics {
  total_requests: number;
  llm_calls: number;
  cache_hits: number;
  pii_blocked: number;
  pii_by_type: Record<string, number>;
  leaked_events: LeakedEvent[];
  used_tokens: number;
  prompt_tokens: number;
  completion_tokens: number;
  saved_tokens: number;
  fallbacks_used: number;
  blocked_by_budget: number;
  spend_usd: number;
  money_saved_usd: number;
}

export interface MetricsSnapshot {
  metrics: GuardWrapMetrics;
  source: "redis" | "local";
}

function getLocalMetricsPath(): string {
  return (
    process.env.GUARDWRAP_STATE_FILE ||
    path.join(os.homedir(), ".guardwrap", "metrics.json")
  );
}

function parseJsonSafe<T>(raw: string | null | undefined, fallback: T): T {
  if (!raw) return fallback;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

function parseMetricsMap(raw: Record<string, string | null | undefined>): GuardWrapMetrics {
  return {
    total_requests: Number.parseInt(raw["gw:total_requests"] || "0", 10) || 0,
    llm_calls: Number.parseInt(raw["gw:llm_calls"] || "0", 10) || 0,
    cache_hits: Number.parseInt(raw["gw:cache_hits"] || "0", 10) || 0,
    pii_blocked: Number.parseInt(raw["gw:pii_blocked"] || "0", 10) || 0,
    pii_by_type: parseJsonSafe<Record<string, number>>(raw["gw:pii_by_type"], {}),
    leaked_events: parseJsonSafe<LeakedEvent[]>(raw["gw:leaked_events"], []),
    used_tokens: Number.parseInt(raw["gw:used_tokens"] || "0", 10) || 0,
    prompt_tokens: Number.parseInt(raw["gw:prompt_tokens"] || "0", 10) || 0,
    completion_tokens: Number.parseInt(raw["gw:completion_tokens"] || "0", 10) || 0,
    saved_tokens: Number.parseInt(raw["gw:saved_tokens"] || "0", 10) || 0,
    fallbacks_used: Number.parseInt(raw["gw:fallbacks_used"] || "0", 10) || 0,
    blocked_by_budget: Number.parseInt(raw["gw:blocked_by_budget"] || "0", 10) || 0,
    spend_usd: Number.parseFloat(raw["gw:spend_usd"] || "0") || 0,
    money_saved_usd: Number.parseFloat(raw["gw:money_saved_usd"] || "0") || 0,
  };
}

async function tryRedisClient() {
  const host = process.env.REDIS_HOST || "localhost";
  const port = Number.parseInt(process.env.REDIS_PORT || "6379", 10);
  const client = createClient({
    socket: {
      host,
      port,
      connectTimeout: 400,
      reconnectStrategy: false,
    },
  });
  client.on("error", () => {});
  try {
    await client.connect();
    return client;
  } catch {
    return null;
  }
}

export async function readMetrics(): Promise<MetricsSnapshot> {
  const redisClient = await tryRedisClient();
  if (redisClient) {
    try {
      const keys = [
        "gw:total_requests",
        "gw:llm_calls",
        "gw:cache_hits",
        "gw:pii_blocked",
        "gw:pii_by_type",
        "gw:leaked_events",
        "gw:used_tokens",
        "gw:prompt_tokens",
        "gw:completion_tokens",
        "gw:saved_tokens",
        "gw:fallbacks_used",
        "gw:blocked_by_budget",
        "gw:spend_usd",
        "gw:money_saved_usd",
      ];
      const values = await redisClient.mGet(keys);
      const map: Record<string, string | null> = {};
      keys.forEach((k, idx) => {
        map[k] = values[idx];
      });
      return { metrics: parseMetricsMap(map), source: "redis" };
    } finally {
      await redisClient.quit().catch(() => {});
    }
  }

  const filePath = getLocalMetricsPath();
  if (!fs.existsSync(filePath)) {
    return { metrics: parseMetricsMap({}), source: "local" };
  }
  try {
    const data = JSON.parse(fs.readFileSync(filePath, "utf-8"));
    return { metrics: parseMetricsMap(data), source: "local" };
  } catch {
    return { metrics: parseMetricsMap({}), source: "local" };
  }
}

export async function resetAllMetrics(): Promise<"redis" | "local"> {
  const redisClient = await tryRedisClient();
  if (redisClient) {
    try {
      const keys = await redisClient.keys("gw:*");
      if (keys.length > 0) {
        await redisClient.del(keys);
      }
      return "redis";
    } finally {
      await redisClient.quit().catch(() => {});
    }
  }

  const filePath = getLocalMetricsPath();
  if (fs.existsSync(filePath)) {
    try {
      const current = JSON.parse(fs.readFileSync(filePath, "utf-8"));
      const cleaned: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(current)) {
        if (!k.startsWith("gw:")) cleaned[k] = v;
      }
      fs.writeFileSync(filePath, JSON.stringify(cleaned, null, 2), "utf-8");
    } catch {
      fs.writeFileSync(filePath, "{}", "utf-8");
    }
  }
  return "local";
}
