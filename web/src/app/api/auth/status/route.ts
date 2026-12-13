import { NextResponse } from "next/server";
import { getSessionUser, hasAnyAccount } from "@/lib/auth";

export async function GET() {
  const user = await getSessionUser();
  return NextResponse.json({
    hasAccount: hasAnyAccount(),
    user,
  });
}
