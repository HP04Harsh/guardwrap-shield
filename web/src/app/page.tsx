import AuthGate from "@/components/AuthGate";
import { getSessionUser, hasAnyAccount } from "@/lib/auth";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const user = await getSessionUser();
  const hasAccount = hasAnyAccount();

  return <AuthGate initialUser={user} initialHasAccount={hasAccount} />;
}
