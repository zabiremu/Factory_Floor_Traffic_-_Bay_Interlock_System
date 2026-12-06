import apiClient from "./client";
import type {
  VehicleEvent,
  VehicleQueue,
} from "../types/telemetry";
import type { PaginatedResponse } from "../types/api";

export async function getVehicleQueue(
  junctionId?: number,
  signal?: AbortSignal
): Promise<VehicleQueue[]> {
  const response = await apiClient.get<
    VehicleQueue[] | PaginatedResponse<VehicleQueue>
  >("telemetry-monitoring/queue/", {
    params: { junction: junctionId },
    signal,
  });

  return Array.isArray(response.data)
    ? response.data
    : response.data.results;
}

export async function getVehicleEvents(
  junctionId?: number,
  signal?: AbortSignal
): Promise<VehicleEvent[]> {
  const response = await apiClient.get<
    VehicleEvent[] | PaginatedResponse<VehicleEvent>
  >("telemetry-monitoring/events/", {
    params: { junction: junctionId },
    signal,
  });

  return Array.isArray(response.data)
    ? response.data
    : response.data.results;
}


