import apiClient from "./client";

import type {
  JunctionCommandRequest,
  JunctionCommandResponse,
} from "../types/command";

import type {
  TrafficPhase,
} from "../types/junction";

export async function submitJunctionCommand(
  junctionId: number,
  command: JunctionCommandRequest,
): Promise<JunctionCommandResponse> {

  const response =
    await apiClient.post<JunctionCommandResponse>(
      `junctions/${junctionId}/commands/`,
      command,
    );

  return response.data;
}

export function requestManualGreen(
  junctionId: number,
  targetPhase: TrafficPhase,
  expectedVersion: number,
  reason: string,
) {
  return submitJunctionCommand(junctionId, {
    command_type: "MANUAL_GREEN_REQUEST",
    target_phase: targetPhase,
    expected_version: expectedVersion,
    reason,
  });
}

export function returnToAutomatic(
  junctionId: number,
  expectedVersion: number,
  reason: string,
) {
  return submitJunctionCommand(junctionId, {
    command_type: "RETURN_TO_AUTOMATIC",
    expected_version: expectedVersion,
    reason,
  });
}
