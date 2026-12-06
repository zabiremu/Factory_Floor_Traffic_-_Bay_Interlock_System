import apiClient from "./client";

import type {
  Junction,
  CreateJunctionRequest,
} from "../types/junction";

import type {
  PaginatedResponse,
} from "../types/api";

export async function getJunctions(
  signal?: AbortSignal,
): Promise<Junction[]> {

  const response = await apiClient.get<
    Junction[] | PaginatedResponse<Junction>
  >("junctions/", { signal });

  return Array.isArray(response.data)
    ? response.data
    : response.data.results;
}

export async function getJunction(
  junctionId: number,
  signal?: AbortSignal,
): Promise<Junction> {

  const response = await apiClient.get<Junction>(
    `junctions/${junctionId}/`,
    { signal },
  );

  return response.data;
}

export async function createJunction(
  data: CreateJunctionRequest,
): Promise<Junction> {

  const response = await apiClient.post<Junction>(
    "junctions/",
    data,
  );

  return response.data;
}
