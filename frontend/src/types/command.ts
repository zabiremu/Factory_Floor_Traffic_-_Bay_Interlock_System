import type {
  TrafficPhase,
  JunctionMode,
  TransitionPhase,
  SignalConfiguration,
} from "./junction";

export interface ManualGreenRequest {
  command_type: "MANUAL_GREEN_REQUEST";
  target_phase: TrafficPhase;
  expected_version: number;
  reason: string;
}

export interface ReturnToAutomaticRequest {
  command_type: "RETURN_TO_AUTOMATIC";
  expected_version: number;
  reason: string;
}

export type JunctionCommandRequest =
  | ManualGreenRequest
  | ReturnToAutomaticRequest;

export interface JunctionCommandResponse {
  status: string;
  junction_id: number;
  mode: JunctionMode;
  requested_phase?: TrafficPhase;
  transition_phase?: TransitionPhase;
  desired_signals?: SignalConfiguration;
  actual_signals?: SignalConfiguration;
  command_id?: string | null;
  version: number;
}
