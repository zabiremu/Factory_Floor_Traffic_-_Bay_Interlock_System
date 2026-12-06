import type { VehicleEvent } from "../../types/telemetry";
import VehiclePriorityBadge from "./VehiclePriorityBadge";

export default function TelemetryEventTable({
  events,
}: {
  events: VehicleEvent[];
}) {
  const sortedEvents = [...events].sort(
    (a, b) =>
      new Date(b.timestamp).getTime() -
      new Date(a.timestamp).getTime()
  );

  return (
    <section className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
      <div className="border-b border-slate-800 p-5">
        <h2 className="text-lg font-semibold text-white">
          Telemetry Event History
        </h2>
        <p className="text-sm text-slate-400">
          Latest received vehicle events
        </p>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-800 text-slate-400">
            <tr>
              {[
                "Event ID",
                "Vehicle",
                "Junction",
                "Type",
                "Event",
                "Direction",
                "Sequence",
                "Timestamp",
              ].map((heading) => (
                <th key={heading} className="whitespace-nowrap p-4">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>

          <tbody className="divide-y divide-slate-800">
            {sortedEvents.map((event) => (
              <tr
                key={event.event_id}
                className="text-slate-300 hover:bg-slate-800/50"
              >
                <td
                  title={event.event_id}
                  className="p-4 font-mono text-xs"
                >
                  {event.event_id}
                </td>
                <td className="p-4">{event.vehicle_id}</td>
                <td className="p-4">{event.junction}</td>
                <td className="p-4">
                  {event.vehicle_type ? (
                    <VehiclePriorityBadge type={event.vehicle_type} />
                  ) : (
                    "Unknown"
                  )}
                </td>
                <td className="p-4">{event.event_type}</td>
                <td className="p-4">{event.direction}</td>
                <td className="p-4">{event.sequence_no}</td>
                <td className="whitespace-nowrap p-4">
                  {new Date(event.timestamp).toLocaleString()}
                </td>
              </tr>
            ))}

            {sortedEvents.length === 0 && (
              <tr>
                <td colSpan={8} className="p-10 text-center text-slate-500">
                  No telemetry events found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
