import { useState } from "react";
import type { ReactNode } from "react";

import { AuthContext } from "./auth-context";

import {
  login as apiLogin,
  logout as apiLogout,
} from "../api/auth";

import type { Credentials } from "../types/api";

export function AuthProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [username, setUsername] =
    useState<string | null>(null);

  const [isLoading, setIsLoading] =
    useState(false);

  async function login(credentials: Credentials) {
    setIsLoading(true);

    try {
      await apiLogin(credentials);
      setUsername(credentials.username);
    } catch (error) {
      apiLogout();
      setUsername(null);
      throw error;
    } finally {
      setIsLoading(false);
    }
  }

  function logout() {
    apiLogout();
    setUsername(null);
  }

  return (
    <AuthContext.Provider
      value={{
        isAuthenticated: username !== null,
        username,
        isLoading,
        login,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
