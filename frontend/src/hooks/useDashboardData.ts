import { useEffect, useState } from "react";

import { getJunctions } from "../api/junctions";
import { getControllers } from "../api/controllers";
import { normalizeAPIError } from "../api/client";

import type { Junction } from "../types/junction";
import type { Controller } from "../types/controller";

const configuredInterval = Number(
  import.meta.env.VITE_POLL_INTERVAL_MS || 1000,
);

const POLL_INTERVAL =
  Number.isFinite(configuredInterval)
    ? Math.max(1000, configuredInterval)
    : 1000;

export function useDashboardData() {
  const [junctions, setJunctions] =
    useState<Junction[]>([]);

  const [controllers, setControllers] =
    useState<Controller[]>([]);

  const [isLoading, setIsLoading] =
    useState(true);

  const [error, setError] =
    useState<string | null>(null);

  const [lastUpdated, setLastUpdated] =
    useState<number | null>(null);

  const [now, setNow] = useState(Date.now);

  useEffect(() => {
    const controller = new AbortController();

    let timer: ReturnType<typeof setTimeout>;

    async function poll() {
      try {
        const results = await Promise.all([
          getJunctions(controller.signal),
          getControllers(controller.signal),
        ]);

        if (controller.signal.aborted) return;

        setJunctions(results[0]);
        setControllers(results[1]);
        setLastUpdated(Date.now());
        setError(null);

      } catch (error) {
        if (controller.signal.aborted) return;

        setError(normalizeAPIError(error).message);

      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
          timer = setTimeout(poll, POLL_INTERVAL);
        }
      }
    }

    void poll();

    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, []);

  useEffect(() => {
    const timer = setInterval(
      () => setNow(Date.now()),
      500,
    );

    return () => clearInterval(timer);
  }, []);

  const isStale =
    error !== null ||
    lastUpdated === null ||
    now - lastUpdated > 5000;

  return {
    junctions,
    controllers,
    isLoading,
    error,
    lastUpdated,
    isStale,
  };
}
