import apiClient, {
  setCredentials,
  clearCredentials,
} from "./client";

import type {
  APIHealthResponse,
  Credentials,
} from "../types/api";

import { getJunctions } from "./junctions";

export async function checkBackendHealth(
  signal?: AbortSignal,
): Promise<APIHealthResponse> {

  const response =
    await apiClient.get<APIHealthResponse>(
      "",
      { signal },
    );

  return response.data;
}

export async function login(
  credentials: Credentials,
): Promise<void> {

  setCredentials(credentials);

  try {
    await getJunctions();
  } catch (error) {
    clearCredentials();
    throw error;
  }
}

export function logout(): void {
  clearCredentials();
}
