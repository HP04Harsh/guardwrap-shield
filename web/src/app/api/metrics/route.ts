import { NextResponse } from "next/server";
import { getSessionUser } from "@/lib/auth";
import { readMetrics, resetAllMetrics } from "@/lib/metrics";

export async function GET() {
  const user = await getSessionUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }
  const snapshot = await readMetrics();
  return NextResponse.json(snapshot);
}

export async function DELETE() {
  const user = await getSessionUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }
  const source = await resetAllMetrics();
  const snapshot = await readMetrics();
  return NextResponse.json({ ...snapshot, resetSource: source });
}
