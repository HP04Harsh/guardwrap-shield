"use client";

import { useState } from "react";
import type { PublicUser } from "@/lib/auth";
import AuthScreen from "./AuthScreen";
import Dashboard from "./Dashboard";

interface AuthGateProps {
  initialUser: PublicUser | null;
  initialHasAccount: boolean;
}

export default function AuthGate({ initialUser, initialHasAccount }: AuthGateProps) {
  const [user, setUser] = useState<PublicUser | null>(initialUser);
  const [hasAccount, setHasAccount] = useState<boolean>(initialHasAccount);

  if (!user) {
    return (
      <AuthScreen
        hasAccount={hasAccount}
        onAuthenticated={(loggedInUser) => {
          setHasAccount(true);
          setUser(loggedInUser);
        }}
      />
    );
  }

  return (
    <Dashboard
      user={user}
      onLogout={() => {
        setHasAccount(true);
        setUser(null);
      }}
    />
  );
}
