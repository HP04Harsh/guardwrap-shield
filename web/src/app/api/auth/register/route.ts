import { NextResponse } from "next/server";
import {
  createFirstAccount,
  hasAnyAccount,
  SESSION_COOKIE,
  signSessionToken,
} from "@/lib/auth";

export async function POST(request: Request) {
  if (hasAnyAccount()) {
    return NextResponse.json(
      { error: "An account already exists. Please sign in." },
      { status: 409 }
    );
  }

  const body = await request.json().catch(() => null);
  const name = typeof body?.name === "string" ? body.name.trim() : "";
  const email = typeof body?.email === "string" ? body.email.trim() : "";
  const password = typeof body?.password === "string" ? body.password : "";

  if (!name || !email.includes("@") || password.length < 6) {
    return NextResponse.json(
      { error: "Provide a valid name, email, and password (min 6 characters)." },
      { status: 400 }
    );
  }

  const user = createFirstAccount(name, email, password);
  const token = signSessionToken(user);

  const response = NextResponse.json({ user }, { status: 201 });
  response.cookies.set(SESSION_COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: 7 * 24 * 60 * 60,
  });
  return response;
}
