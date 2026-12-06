import type {
  SignalConfiguration,
} from "./junction";

export type ControllerStatus =
  | "ONLINE"
  | "OFFLINE"
  | "DEGRADED";

export type CommandStatus =
  | "PENDING"
  | "ACK"
  | "NACK"
  | "OFFLINE"
  | "TIMEOUT";

export interface Controller {
  id: number;
  junction: number;
  name: string;
  status: ControllerStatus;
  last_ack_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ControllerCommand {
  id: number;
  controller: number;
  command_id: string;
  command_type: string;
  desired_state: SignalConfiguration;
  status: CommandStatus;
  state_version: number | null;
  sent_at: string;
  acknowledged_at: string | null;
  response_message: string;
}
