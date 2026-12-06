import { useEffect, useState } from "react";
import { checkBackendHealth } from "../../api/auth";

type ConnectionStatus =
  | "CHECKING"
  | "CONNECTED"
  | "DISCONNECTED";

export default function BackendStatus() {
  const [status, setStatus] =
    useState<ConnectionStatus>("CHECKING");

  useEffect(() => {
    const controller = new AbortController();

    let timer: ReturnType<typeof setTimeout>;

    async function check() {
      try {
        await checkBackendHealth(controller.signal);

        if (!controller.signal.aborted) {
          setStatus("CONNECTED");
        }

      } catch {
        if (!controller.signal.aborted) {
          setStatus("DISCONNECTED");
        }

      } finally {
        if (!controller.signal.aborted) {
          timer = setTimeout(check, 5000);
        }
      }
    }

    void check();

    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, []);

  const connected = status === "CONNECTED";

  return (
    <div className="flex items-center gap-2
      text-sm text-slate-300">

      <span className={`w-2.5 h-2.5 rounded-full ${
        connected
          ? "bg-emerald-500"
          : status === "CHECKING"
          ? "bg-amber-500"
          : "bg-red-500"
      }`} />

      {status === "CHECKING"
        ? "Connecting..."
        : connected
        ? "Backend Connected"
        : "Backend Disconnected"}

    </div>
  );
}
