import { NextResponse } from "next/server";
import {
  authenticateUser,
  hasAnyAccount,
  SESSION_COOKIE,
  signSessionToken,
} from "@/lib/auth";

export async function POST(request: Request) {
  if (!hasAnyAccount()) {
    return NextResponse.json(
      { error: "No local account exists yet. Complete first-time setup." },
      { status: 400 }
    );
  }

  const body = await request.json().catch(() => null);
  const email = typeof body?.email === "string" ? body.email : "";
  const password = typeof body?.password === "string" ? body.password : "";

  const user = authenticateUser(email, password);
  if (!user) {
    return NextResponse.json({ error: "Invalid email or password." }, { status: 401 });
  }

  const token = signSessionToken(user);
  const response = NextResponse.json({ user });
  response.cookies.set(SESSION_COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: 7 * 24 * 60 * 60,
  });
  return response;
}
