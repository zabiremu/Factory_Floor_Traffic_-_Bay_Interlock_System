import { useEffect, useState } from "react";
import { History, AlertTriangle } from "lucide-react";

import type {
  ControllerCommand,
} from "../../types/controller";

import {
  getControllerCommands,
} from "../../api/controllers";

import {
  normalizeAPIError,
} from "../../api/client";

import ControllerStatusBadge from "./ControllerStatusBadge";

interface Props {
  controllerId: number;
}

function formatDate(value?: string | null) {
  if (!value) return "Not available";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? "Invalid date"
    : date.toLocaleString();
}

export default function ControllerCommandHistory({
  controllerId,
}: Props) {

  const [commands, setCommands] =
    useState<ControllerCommand[]>([]);

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState("");

  const [filter, setFilter] = useState("ALL");

  const [lastUpdated, setLastUpdated] =
    useState<number | null>(null);

  useEffect(() => {

    let active = true;

    let timer: ReturnType<typeof setTimeout>;

    async function load() {

      try {

        const response =
          await getControllerCommands(controllerId);

        if (!active) return;

        const items = Array.isArray(response)
          ? response
          : (
              response as {
                results: ControllerCommand[];
              }
            ).results;

        if (!Array.isArray(items)) {
          throw new Error("Invalid command history response.");
        }

        setCommands(items);
        setError("");
        setLastUpdated(Date.now());

      } catch (error) {

        if (!active) return;

        setError(normalizeAPIError(error).message);

      } finally {

        if (active) {

          setLoading(false);

          timer = setTimeout(load, 2000);

        }
      }
    }

    void load();

    return () => {
      active = false;
      clearTimeout(timer);
    };

  }, [controllerId]);

  const filtered = commands
    .filter(
      (command) =>
        filter === "ALL" ||
        command.status === filter,
    )
    .sort(
      (a, b) =>
        new Date(b.sent_at).getTime() -
        new Date(a.sent_at).getTime(),
    );

  return (
    <section className="rounded-xl border
      border-slate-800 bg-slate-900 p-5 space-y-4">

      <div className="flex flex-wrap items-center
        justify-between gap-3">

        <div className="flex items-center gap-2">

          <History
            size={20}
            className="text-sky-400"
          />

          <h2 className="font-semibold text-white">
            Controller Command History
          </h2>

        </div>

        <select
          value={filter}
          onChange={(event) =>
            setFilter(event.target.value)
          }
          className="rounded-lg bg-slate-950
            border border-slate-700 p-2
            text-sm text-slate-300"
        >

          {[
            "ALL",
            "PENDING",
            "ACK",
            "NACK",
            "OFFLINE",
            "TIMEOUT",
          ].map((status) => (

            <option key={status} value={status}>
              {status}
            </option>

          ))}

        </select>

      </div>

      {lastUpdated && (
        <p className="text-xs text-slate-500">
          Last refreshed: {
            new Date(lastUpdated).toLocaleTimeString()
          }
        </p>
      )}

      {error && (
        <div role="alert"
          className="rounded-lg border
          border-red-800 bg-red-950/40 p-3
          text-sm text-red-300 flex gap-2">

          <AlertTriangle size={18} />

          <span>
            {error}. Showing last available data.
          </span>

        </div>
      )}

      {loading ? (

        <p className="text-sm text-slate-400">
          Loading command history...
        </p>

      ) : (

        <div className="overflow-x-auto">

          <table className="w-full text-left text-sm">

            <thead className="text-slate-400
              border-b border-slate-800">

              <tr>
                <th className="p-3">Command ID</th>
                <th className="p-3">Type</th>
                <th className="p-3">Status</th>
                <th className="p-3">Sent At</th>
                <th className="p-3">Acknowledged At</th>
                <th className="p-3">Response</th>
              </tr>

            </thead>

            <tbody>

              {filtered.map((command) => (

                <tr
                  key={command.command_id}
                  className="border-b border-slate-800
                    hover:bg-slate-800/50 text-slate-300"
                >

                  <td
                    className="p-3 font-mono text-xs"
                    title={command.command_id}
                  >
                    {command.command_id.slice(0, 8)}...
                  </td>

                  <td className="p-3">
                    {command.command_type}
                  </td>

                  <td className="p-3">
                    <ControllerStatusBadge
                      status={command.status}
                    />
                  </td>

                  <td className="p-3 whitespace-nowrap">
                    {formatDate(command.sent_at)}
                  </td>

                  <td className="p-3 whitespace-nowrap">
                    {formatDate(command.acknowledged_at)}
                  </td>

                  <td className="p-3">
                    {command.response_message || "-"}
                  </td>

                </tr>

              ))}

              {filtered.length === 0 && (
                <tr>
                  <td
                    colSpan={6}
                    className="p-6 text-center
                      text-slate-500"
                  >
                    No matching commands found.
                  </td>
                </tr>
              )}

            </tbody>

          </table>

        </div>

      )}

    </section>
  );
}
