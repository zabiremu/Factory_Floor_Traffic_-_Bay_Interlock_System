import { Siren } from "lucide-react";
import type { VehicleQueue } from "../../types/telemetry";

export default function EmergencyAlert({
  queue,
}: {
  queue: VehicleQueue[];
}) {
  const emergencies = queue.filter(
    (vehicle) =>
      vehicle.is_waiting && vehicle.vehicle_type === "EMERGENCY"
  );

  if (emergencies.length === 0) return null;

  return (
    <section className="rounded-xl border border-red-500/40 bg-red-500/10 p-5">
      <div className="flex items-center gap-3">
        <Siren className="h-7 w-7 text-red-400" />

        <div>
          <h2 className="font-bold text-red-400">
            Emergency Vehicle Detected
          </h2>
          <p className="text-sm text-red-300">
            {emergencies.length} emergency vehicle(s) waiting.
          </p>
        </div>
      </div>

      <div className="mt-4 space-y-2">
        {emergencies.map((vehicle) => (
          <div
            key={vehicle.id}
            className="rounded-lg bg-red-950/40 p-3 text-sm text-red-200"
          >
            {vehicle.vehicle_id} | Junction {vehicle.junction} |
            {" "}{vehicle.direction}
          </div>
        ))}
      </div>

      <p className="mt-3 text-xs text-red-300">
        Emergency handling is controlled by the backend safety engine.
      </p>
    </section>
  );
}
