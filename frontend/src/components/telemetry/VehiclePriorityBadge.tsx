import type { VehicleType } from "../../types/telemetry";

const styles: Record<VehicleType, string> = {
  EMERGENCY: "bg-red-500/15 text-red-400",
  TRUCK: "bg-yellow-500/15 text-yellow-400",
  FORKLIFT: "bg-purple-500/15 text-purple-400",
  EMPLOYEE_VEHICLE: "bg-blue-500/15 text-blue-400",
};

export default function VehiclePriorityBadge({
  type,
}: {
  type: VehicleType;
}) {
  return (
    <span
      className={`rounded-full px-3 py-1 text-xs font-semibold ${
        styles[type] ?? "bg-slate-700 text-slate-300"
      }`}
    >
      {type.replaceAll("_", " ")}
    </span>
  );
}
