import { useEffect, useState } from "react";

import {
  getVehicleQueue,
  getVehicleEvents,
} from "../api/telemetry";

import type {
  VehicleQueue,
  VehicleEvent,
} from "../types/telemetry";

interface TelemetrySnapshot {
  junctionId: number | undefined;
  queue: VehicleQueue[];
  events: VehicleEvent[];
  isLoading: boolean;
  error: string | null;
  lastUpdated: number | null;
}

export function useTelemetryData(junctionId?: number) {
  const [snapshot, setSnapshot] =
    useState<TelemetrySnapshot>({
      junctionId,
      queue: [],
      events: [],
      isLoading: true,
      error: null,
      lastUpdated: null,
    });

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;

    const controller = new AbortController();

    const fetchTelemetry = async () => {
      try {
        const [queueData, eventData] =
          await Promise.all([
            getVehicleQueue(
              junctionId,
              controller.signal
            ),
            getVehicleEvents(
              junctionId,
              controller.signal
            ),
          ]);

        if (!active) return;

        setSnapshot({
          junctionId,
          queue: queueData,
          events: eventData,
          isLoading: false,
          error: null,
          lastUpdated: Date.now(),
        });
      } catch (err) {
        if (!active || controller.signal.aborted) {
          return;
        }

        console.error("Telemetry refresh failed:", err);

        setSnapshot((previous) => ({
          junctionId,
          queue:
            previous.junctionId === junctionId
              ? previous.queue
              : [],
          events:
            previous.junctionId === junctionId
              ? previous.events
              : [],
          isLoading: false,
          error:
            err instanceof Error
              ? err.message
              : "Unable to refresh telemetry data.",
          lastUpdated:
            previous.junctionId === junctionId
              ? previous.lastUpdated
              : null,
        }));
      } finally {
        if (active) {
          timer = setTimeout(fetchTelemetry, 2000);
        }
      }
    };

    void fetchTelemetry();

    return () => {
      active = false;
      controller.abort();
      clearTimeout(timer);
    };
  }, [junctionId]);

  const matchesJunction =
    snapshot.junctionId === junctionId;

  return {
    queue: matchesJunction ? snapshot.queue : [],
    events: matchesJunction ? snapshot.events : [],
    isLoading:
      !matchesJunction || snapshot.isLoading,
    error: matchesJunction ? snapshot.error : null,
    lastUpdated:
      matchesJunction ? snapshot.lastUpdated : null,
  };
}

export default useTelemetryData;
