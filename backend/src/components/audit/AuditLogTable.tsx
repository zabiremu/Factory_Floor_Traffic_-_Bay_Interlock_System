import type { AuditLog } from "../../types/audit";
import type { Junction } from "../../types/junction";

import SeverityBadge from "./SeverityBadge";

interface Props {
  logs: AuditLog[];
  junctions: Junction[];
}

export default function AuditLogTable({
  logs,
  junctions,
}: Props) {

  return (
    <div className="overflow-x-auto rounded-xl
      border border-slate-800 bg-slate-900">

      <table className="w-full text-left text-sm">

        <thead className="border-b border-slate-800
          bg-slate-950 text-slate-400">

          <tr>
            <th className="p-4">Timestamp</th>
            <th className="p-4">Junction</th>
            <th className="p-4">Severity</th>
            <th className="p-4">Event</th>
            <th className="p-4">Source</th>
            <th className="p-4">Description</th>
            <th className="p-4">Payload</th>
          </tr>

        </thead>

        <tbody>

          {logs.map((log) => {

            const junction = junctions.find(
              (item) => item.id === log.junction,
            );

            return (

              <tr
                key={log.id}
                className="border-b border-slate-800
                  align-top text-slate-300
                  hover:bg-slate-800/40"
              >

                <td className="p-4 whitespace-nowrap">
                  {new Date(
                    log.created_at,
                  ).toLocaleString()}
                </td>

                <td className="p-4">
                  {junction?.name ??
                    (log.junction
                      ? `#${log.junction}`
                      : "System")}
                </td>

                <td className="p-4">
                  <SeverityBadge
                    severity={log.severity}
                  />
                </td>

                <td className="p-4 font-mono
                  text-xs text-sky-300">

                  {log.event_type}

                </td>

                <td className="p-4">
                  {log.source}
                </td>

                <td className="p-4 min-w-64">
                  {log.description}
                </td>

                <td className="p-4">

                  <details>

                    <summary className="cursor-pointer
                      text-xs text-sky-400">

                      View JSON

                    </summary>

                    <pre className="mt-2 max-w-80
                      max-h-64 overflow-auto rounded-lg
                      bg-slate-950 p-3 text-xs
                      text-slate-300 whitespace-pre-wrap
                      break-all">

                      {JSON.stringify(
                        log.payload,
                        null,
                        2,
                      )}

                    </pre>

                  </details>

                </td>

              </tr>

            );
          })}

          {logs.length === 0 && (

            <tr>

              <td
                colSpan={7}
                className="p-10 text-center
                  text-slate-500"
              >

                No matching audit records found.

              </td>

            </tr>

          )}

        </tbody>

      </table>

    </div>
  );
}
