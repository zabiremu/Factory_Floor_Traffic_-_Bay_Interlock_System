import { useState } from "react";
import type { FormEvent } from "react";

import {
  Navigate,
  useNavigate,
} from "react-router-dom";

import {
  ShieldCheck,
  User,
  Lock,
  Eye,
  EyeOff,
  LoaderCircle,
  AlertCircle,
} from "lucide-react";

import { useAuth } from "../hooks/useAuth";
import { normalizeAPIError } from "../api/client";

export default function LoginPage() {
  const {
    login,
    isAuthenticated,
    isLoading,
  } = useAuth();

  const navigate = useNavigate();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    if (isLoading) return;

    setError("");

    try {
      await login({
        username: username.trim(),
        password,
      });

      setPassword("");
      navigate("/dashboard", { replace: true });

    } catch (error) {
      setPassword("");
      setError(normalizeAPIError(error).message);
    }
  }

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  return (
    <main className="min-h-screen bg-slate-950
      flex items-center justify-center p-6">

      <div className="w-full max-w-md">

        <div className="text-center mb-8">

          <div className="mx-auto mb-5 w-20 h-20
            rounded-2xl bg-blue-950 border
            border-blue-800 flex items-center
            justify-center">

            <ShieldCheck
              size={42}
              className="text-sky-400"
            />

          </div>

          <h1 className="text-3xl font-bold
            text-white">
            Factory Traffic Control
          </h1>

          <p className="text-slate-400 mt-2">
            Traffic &amp; Bay Interlock System
          </p>

        </div>

        <div className="rounded-2xl bg-slate-900
          border border-slate-800 p-8 shadow-2xl">

          <h2 className="text-xl font-semibold
            text-white">
            Operator Login
          </h2>

          <p className="text-slate-400 text-sm
            mt-2 mb-6">
            Sign in to access the control dashboard.
          </p>

          {error && (
            <div role="alert" className="mb-5 p-3
              rounded-lg bg-red-950/50
              border border-red-800 text-red-300
              flex gap-2 text-sm">

              <AlertCircle size={18} />
              <span>{error}</span>

            </div>
          )}

          <form
            onSubmit={handleSubmit}
            className="space-y-5"
          >

            <div>
              <label htmlFor="username"
                className="block mb-2 text-sm
                font-medium text-slate-300">
                Username
              </label>

              <div className="relative">

                <User size={18}
                  className="absolute left-3 top-3.5
                  text-slate-500" />

                <input
                  id="username"
                  type="text"
                  autoComplete="username"
                  value={username}
                  onChange={(event) =>
                    setUsername(event.target.value)
                  }
                  required
                  disabled={isLoading}
                  placeholder="Enter username"
                  className="w-full rounded-lg
                    border border-slate-700
                    bg-slate-950 py-3 pl-10 pr-4
                    text-white outline-none
                    focus:border-blue-500"
                />

              </div>
            </div>

            <div>
              <label htmlFor="password"
                className="block mb-2 text-sm
                font-medium text-slate-300">
                Password
              </label>

              <div className="relative">

                <Lock size={18}
                  className="absolute left-3 top-3.5
                  text-slate-500" />

                <input
                  id="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(event) =>
                    setPassword(event.target.value)
                  }
                  required
                  disabled={isLoading}
                  placeholder="Enter password"
                  className="w-full rounded-lg
                    border border-slate-700
                    bg-slate-950 py-3 pl-10 pr-12
                    text-white outline-none
                    focus:border-blue-500"
                />

                <button
                  type="button"
                  aria-label={showPassword
                    ? "Hide password"
                    : "Show password"}
                  onClick={() =>
                    setShowPassword(!showPassword)
                  }
                  className="absolute right-3 top-3.5
                    text-slate-400 hover:text-white"
                >
                  {showPassword
                    ? <EyeOff size={18} />
                    : <Eye size={18} />}
                </button>

              </div>
            </div>

            <button
              type="submit"
              disabled={isLoading || !username.trim()
                || !password}
              className="w-full rounded-lg
                bg-blue-600 hover:bg-blue-500
                disabled:opacity-50
                text-white font-semibold py-3
                flex items-center justify-center gap-2"
            >

              {isLoading && (
                <LoaderCircle
                  size={18}
                  className="animate-spin"
                />
              )}

              {isLoading ? "Signing in..." : "Sign In"}

            </button>

          </form>

          <div className="border-t border-slate-800
            mt-6 pt-5 flex items-center
            justify-center gap-2 text-slate-500
            text-xs">

            <ShieldCheck size={15} />
            Authorized personnel only

          </div>

        </div>

        <footer className="text-center mt-8
          text-xs text-slate-500">

          <p className="font-semibold">
            CSI SMART TECH
          </p>

          <p className="mt-2">
            Factory Floor Safety Management System
          </p>

        </footer>

      </div>
    </main>
  );
}
