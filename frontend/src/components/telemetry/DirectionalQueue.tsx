import type { VehicleQueue } from "../../types/telemetry";

export default function DirectionalQueue({
  queue,
}: {
  queue: VehicleQueue[];
}) {
  const directions = ["NORTH", "SOUTH", "EAST", "WEST"] as const;

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">
      <h2 className="mb-5 text-lg font-semibold text-white">
        Directional Queue
      </h2>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {directions.map((direction) => {
          const count = queue.filter(
            (vehicle) =>
              vehicle.direction === direction && vehicle.is_waiting
          ).length;

          return (
            <div
              key={direction}
              className="rounded-xl border border-slate-700 bg-slate-800 p-5 text-center"
            >
              <p className="text-sm text-slate-400">{direction}</p>
              <p className="mt-2 text-3xl font-bold text-sky-400">
                {count}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Waiting Vehicles
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
