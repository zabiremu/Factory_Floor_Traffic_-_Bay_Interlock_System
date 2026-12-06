import { useEffect, useState } from "react";
import { Activity, Car, Siren, Truck, Forklift } from "lucide-react";

import { useTelemetryData } from "../hooks/useTelemetryData";
import { useDashboardData } from "../hooks/useDashboardData";

import DirectionalQueue from "../components/telemetry/DirectionalQueue";
import EmergencyAlert from "../components/telemetry/EmergencyAlert";
import VehicleQueueTable from "../components/telemetry/VehicleQueueTable";
import TelemetryEventTable from "../components/telemetry/TelemetryEventTable";

function TelemetryContent({ junctionId }: { junctionId?: number }) {
  const {
    queue,
    events,
    isLoading,
    error,
    lastUpdated,
  } = useTelemetryData(junctionId);

  const [now, setNow] = useState(Date.now);

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  const isStale =
    Boolean(error) ||
    lastUpdated === null ||
    now - lastUpdated > 5000;

  const waiting = queue.filter((vehicle) => vehicle.is_waiting);

  const stats = [
    {
      label: "Waiting Vehicles",
      value: waiting.length,
      icon: Car,
      color: "text-sky-400",
    },
    {
      label: "Emergency",
      value: waiting.filter(
        (vehicle) => vehicle.vehicle_type === "EMERGENCY"
      ).length,
      icon: Siren,
      color: "text-red-400",
    },
    {
      label: "Trucks",
      value: waiting.filter(
        (vehicle) => vehicle.vehicle_type === "TRUCK"
      ).length,
      icon: Truck,
      color: "text-yellow-400",
    },
    {
      label: "Forklifts",
      value: waiting.filter(
        (vehicle) => vehicle.vehicle_type === "FORKLIFT"
      ).length,
      icon: Forklift,
      color: "text-purple-400",
    },
    {
      label: "Employee Vehicles",
      value: waiting.filter(
        (vehicle) => vehicle.vehicle_type === "EMPLOYEE_VEHICLE"
      ).length,
      icon: Car,
      color: "text-blue-400",
    },
  ];

  if (isLoading) {
    return (
      <div className="rounded-xl bg-slate-900 p-10 text-center text-slate-400">
        Loading telemetry data...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <span className={isStale ? "text-yellow-400" : "text-green-400"}>
          {isStale ? "Data unavailable or stale" : "Live Monitoring"}
        </span>

        <span className="text-xs text-slate-500">
          Last update:{" "}
          {lastUpdated
            ? new Date(lastUpdated).toLocaleTimeString()
            : "Never"}
        </span>
      </div>

      {isStale && (
        <div className="rounded-xl border border-yellow-500/30 bg-yellow-500/10 p-4 text-yellow-300">
          {error ?? "Telemetry data is not current."}
          {" "}Do not rely on stale data for operational decisions.
        </div>
      )}

      {!isStale && <EmergencyAlert queue={queue} />}

      <div className="grid grid-cols-2 gap-4 xl:grid-cols-5">
        {stats.map((stat) => {
          const Icon = stat.icon;

          return (
            <div
              key={stat.label}
              className="rounded-xl border border-slate-800 bg-slate-900 p-5"
            >
              <Icon className={`mb-3 h-6 w-6 ${stat.color}`} />

              <p className="text-sm text-slate-400">
                {stat.label}
              </p>

              <p className={`mt-2 text-3xl font-bold ${stat.color}`}>
                {isStale ? "--" : stat.value}
              </p>
            </div>
          );
        })}
      </div>

      {!isStale && (
        <>
          <DirectionalQueue queue={queue} />
          <VehicleQueueTable queue={queue} />
          <TelemetryEventTable events={events} />
        </>
      )}
    </div>
  );
}

export default function TelemetryPage() {
  const [junctionId, setJunctionId] = useState<number | undefined>();
  const { junctions } = useDashboardData();

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <Activity className="h-7 w-7 text-sky-400" />
            <h1 className="text-2xl font-bold text-white">
              Vehicle Telemetry
            </h1>
          </div>

          <p className="mt-2 text-sm text-slate-400">
            Monitor vehicle queues, priorities and telemetry events.
          </p>
        </div>

        <select
          value={junctionId ?? ""}
          onChange={(event) =>
            setJunctionId(
              event.target.value
                ? Number(event.target.value)
                : undefined
            )
          }
          className="rounded-lg border border-slate-700 bg-slate-900 px-4 py-3 text-white"
        >
          <option value="">All Junctions</option>

          {junctions.map((junction) => (
            <option key={junction.id} value={junction.id}>
              {junction.name}
            </option>
          ))}
        </select>
      </div>

      <TelemetryContent
        key={junctionId ?? "all"}
        junctionId={junctionId}
      />
    </div>
  );
}
