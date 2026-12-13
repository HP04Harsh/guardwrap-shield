import { execFile } from "child_process";
import path from "path";
import { promisify } from "util";
import { NextResponse } from "next/server";
import { getSessionUser } from "@/lib/auth";
import { readMetrics } from "@/lib/metrics";

const execFileAsync = promisify(execFile);

export async function POST() {
  const user = await getSessionUser();
  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const projectRoot = path.resolve(process.cwd(), "..");
  const scriptPath = path.join(projectRoot, "app.py");
  const pythonBin = process.env.GUARDWRAP_PYTHON || "python";

  try {
    const { stdout, stderr } = await execFileAsync(pythonBin, [scriptPath], {
      cwd: projectRoot,
      timeout: 120_000,
    });
    const snapshot = await readMetrics();
    return NextResponse.json({
      ok: true,
      output: stdout.trim(),
      warnings: stderr.trim(),
      ...snapshot,
    });
  } catch (err: unknown) {
    const e = err as { stdout?: string; stderr?: string; message?: string };
    return NextResponse.json(
      {
        ok: false,
        error: e.message || "Simulation failed",
        output: e.stdout || "",
        warnings: e.stderr || "",
      },
      { status: 500 }
    );
  }
}
