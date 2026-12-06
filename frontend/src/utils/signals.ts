import type {
  SignalConfiguration,
  Direction,
} from "../types/junction";

export const DIRECTIONS: Direction[] = [
  "NORTH",
  "SOUTH",
  "EAST",
  "WEST",
];

export function signalsMatch(
  desired: SignalConfiguration,
  actual: SignalConfiguration,
): boolean {
  return DIRECTIONS.every(
    (direction) =>
      desired[direction] === actual[direction],
  );
}

export function describeSignals(
  signals: SignalConfiguration,
): string {

  const nsGreen =
    signals.NORTH === "GREEN" &&
    signals.SOUTH === "GREEN";

  const ewGreen =
    signals.EAST === "GREEN" &&
    signals.WEST === "GREEN";

  if (nsGreen && ewGreen) {
    return "CONFLICTING GREEN";
  }

  if (DIRECTIONS.every(
    (direction) => signals[direction] === "RED"
  )) {
    return "ALL RED";
  }

  if (nsGreen &&
    signals.EAST === "RED" &&
    signals.WEST === "RED"
  ) {
    return "NORTH-SOUTH GREEN";
  }

  if (ewGreen &&
    signals.NORTH === "RED" &&
    signals.SOUTH === "RED"
  ) {
    return "EAST-WEST GREEN";
  }

  if (
    signals.NORTH === "YELLOW" &&
    signals.SOUTH === "YELLOW" &&
    signals.EAST === "RED" &&
    signals.WEST === "RED"
  ) {
    return "NORTH-SOUTH YELLOW";
  }

  if (
    signals.EAST === "YELLOW" &&
    signals.WEST === "YELLOW" &&
    signals.NORTH === "RED" &&
    signals.SOUTH === "RED"
  ) {
    return "EAST-WEST YELLOW";
  }

  return "INVALID OR UNKNOWN STATE";
}
