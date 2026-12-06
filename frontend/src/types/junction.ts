export type SignalColor =
  | "RED"
  | "YELLOW"
  | "GREEN";

export type Direction =
  | "NORTH"
  | "SOUTH"
  | "EAST"
  | "WEST";

export type TrafficPhase = "NS" | "EW";

export type SignalConfiguration = Record<
  Direction,
  SignalColor
>;

export type JunctionMode =
  | "AUTOMATIC"
  | "MANUAL"
  | "EMERGENCY"
  | "DEGRADED"
  | "FAIL_SAFE";

export type TransitionPhase =
  | "IDLE"
  | "YELLOW"
  | "ALL_RED"
  | "GREEN_PENDING";

export interface JunctionState {
  desired_signals: SignalConfiguration;
  actual_signals: SignalConfiguration;
  mode: JunctionMode;
  transition_phase: TransitionPhase;
  transition_target: SignalConfiguration | null;
  transition_started_at: string | null;
  transition_deadline: string | null;
  version: number;
  updated_at: string;
}

export interface Junction {
  id: number;
  code: string;
  name: string;
  location: string;
  is_active: boolean;
  state: JunctionState | null;
  created_at: string;
  updated_at: string;
}

export interface CreateJunctionRequest {
  code: string;
  name: string;
  location?: string;
  is_active?: boolean;
}
