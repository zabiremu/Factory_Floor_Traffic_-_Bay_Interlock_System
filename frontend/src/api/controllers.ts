import apiClient from "./client";

import type {
  Controller,
  ControllerCommand,
  CommandStatus,
} from "../types/controller";

import type {
  PaginatedResponse,
} from "../types/api";

export async function getControllers(
  signal?: AbortSignal,
): Promise<Controller[]> {

  const response = await apiClient.get<
    Controller[] | PaginatedResponse<Controller>
  >("controllers/", { signal });

  return Array.isArray(response.data)
    ? response.data
    : response.data.results;
}

export async function getController(
  controllerId: number,
): Promise<Controller> {

  const response = await apiClient.get<Controller>(
    `controllers/${controllerId}/`,
  );

  return response.data;
}

export async function getControllerCommands(
  controllerId: number,
  status?: CommandStatus,
): Promise<ControllerCommand[]> {

  const response = await apiClient.get<
    ControllerCommand[] |
    PaginatedResponse<ControllerCommand>
  >(
    `controllers/${controllerId}/commands/`,
    {
      params: status ? { status } : {},
    },
  );

  return Array.isArray(response.data)
    ? response.data
    : response.data.results;
}
