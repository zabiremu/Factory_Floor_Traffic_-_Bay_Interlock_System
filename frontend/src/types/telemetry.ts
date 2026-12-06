export type VehicleType =
  | "EMERGENCY"
  | "TRUCK"
  | "FORKLIFT"
  | "EMPLOYEE_VEHICLE";

export type VehicleDirection =
  | "NORTH"
  | "SOUTH"
  | "EAST"
  | "WEST";

export interface VehicleEvent {
  id: number;
  event_id: string;
  junction: number;
  vehicle_id: string;
  vehicle_type: VehicleType;
  event_type: string;
  direction: VehicleDirection;
  sequence_no: number;
  timestamp: string;
  received_at: string;
}

export interface VehicleQueue {
  id: number;
  junction: number;
  vehicle_id: string;
  vehicle_type: VehicleType;
  direction: VehicleDirection;
  priority: number;
  is_waiting: boolean;
  last_sequence_no: number;
  waiting_since?: string;
}

export const VEHICLE_PRIORITY: Record<VehicleType, number> = {
  EMERGENCY: 100,
  TRUCK: 40,
  FORKLIFT: 20,
  EMPLOYEE_VEHICLE: 10,
};
