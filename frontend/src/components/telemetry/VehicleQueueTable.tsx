import type { VehicleQueue } from "../../types/telemetry";
import VehiclePriorityBadge from "./VehiclePriorityBadge";

export default function VehicleQueueTable({
  queue,
}: {
  queue: VehicleQueue[];
}) {
  const waitingVehicles = queue
    .filter((vehicle) => vehicle.is_waiting)
    .sort((a, b) => b.priority - a.priority);

  return (
    <section className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
      <div className="border-b border-slate-800 p-5">
        <h2 className="text-lg font-semibold text-white">
          Waiting Vehicle Queue
        </h2>
        <p className="text-sm text-slate-400">
          {waitingVehicles.length} vehicles waiting
        </p>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-800 text-slate-400">
            <tr>
              {[
                "Vehicle ID",
                "Junction",
                "Vehicle Type",
                "Direction",
                "Priority",
                "Waiting Since",
                "Sequence",
              ].map((heading) => (
                <th key={heading} className="whitespace-nowrap p-4">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>

          <tbody className="divide-y divide-slate-800">
            {waitingVehicles.map((vehicle) => (
              <tr
                key={vehicle.id}
                className="text-slate-300 hover:bg-slate-800/50"
              >
                <td className="p-4 font-medium text-white">
                  {vehicle.vehicle_id}
                </td>
                <td className="p-4">{vehicle.junction}</td>
                <td className="p-4">
                  {vehicle.vehicle_type ? (
                    <VehiclePriorityBadge type={vehicle.vehicle_type} />
                  ) : (
                    "Unknown"
                  )}
                </td>
                <td className="p-4">{vehicle.direction}</td>
                <td className="p-4">{vehicle.priority}</td>
                <td className="p-4">
                  {vehicle.waiting_since
                    ? new Date(vehicle.waiting_since).toLocaleString()
                    : "Unavailable"}
                </td>
                <td className="p-4">{vehicle.last_sequence_no}</td>
              </tr>
            ))}

            {waitingVehicles.length === 0 && (
              <tr>
                <td colSpan={7} className="p-10 text-center text-slate-500">
                  No waiting vehicles found in the returned data.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
