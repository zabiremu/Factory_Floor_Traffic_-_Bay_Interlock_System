import {
  TrafficCone,
  Cpu,
  Workflow,
  ShieldAlert,
  AlertTriangle,
  RefreshCw,
  LoaderCircle,
} from "lucide-react";

import { useDashboardData }
  from "../hooks/useDashboardData";

import StatsCard
  from "../components/dashboard/StatsCard";

import JunctionCard
  from "../components/junction/JunctionCard";

export default function DashboardPage() {

  const {
    junctions,
    controllers,
    isLoading,
    error,
    lastUpdated,
    isStale,
  } = useDashboardData();

  const onlineControllers = controllers.filter(
    (controller) => controller.status === "ONLINE",
  ).length;

  const activeTransitions = junctions.filter(
    (junction) =>
      junction.is_active &&
      junction.state &&
      junction.state.transition_phase !== "IDLE",
  ).length;

  const safetyAlerts = junctions.filter(
    (junction) => {
      if (!junction.is_active) return false;

      const controller = controllers.find(
        (item) => item.junction === junction.id,
      );

      return (
        !junction.state ||
        junction.state.mode === "DEGRADED" ||
        junction.state.mode === "FAIL_SAFE" ||
        junction.state.mode === "EMERGENCY" ||
        controller?.status !== "ONLINE"
      );
    },
  ).length;

  return (
    <div className="space-y-6">

      <div className="flex flex-wrap
        justify-between items-center gap-4">

        <div>
          <h1 className="text-3xl font-bold
            text-white">
            Operations Dashboard
          </h1>

          <p className="mt-2 text-slate-400">
            Factory floor traffic monitoring
          </p>
        </div>

        <div className="text-right">

          <div className={`flex items-center
            gap-2 text-sm ${
              isStale
                ? "text-amber-400"
                : "text-emerald-400"
            }`}>

            <RefreshCw size={16} />

            {isStale
              ? "Data unavailable or stale"
              : "Live monitoring"}

          </div>

          {lastUpdated !== null && (
            <p className="text-xs text-slate-500 mt-1">
              Updated: {
                new Date(lastUpdated)
                  .toLocaleTimeString()
              }
            </p>
          )}

        </div>

      </div>

      {isLoading && (
        <div className="flex items-center
          justify-center gap-3 p-12
          text-slate-400">

          <LoaderCircle className="animate-spin" />

          Loading dashboard...

        </div>
      )}

      {error && (
        <div role="alert"
          className="rounded-xl bg-red-950/40
          border border-red-800 p-4
          flex items-center gap-3 text-red-300">

          <AlertTriangle size={20} />

          <div>
            <p className="font-semibold">
              Data connection error
            </p>
            <p className="text-sm mt-1">
              {error}
            </p>
          </div>

        </div>
      )}

      {!isLoading && isStale && (
        <div className="rounded-xl
          border border-amber-800
          bg-amber-950/30 p-4
          text-sm text-amber-300">

          Live data cannot be verified.
          Do not use displayed signal states
          as physical clearance instructions.

        </div>
      )}

      <div className="grid grid-cols-1
        sm:grid-cols-2 xl:grid-cols-4 gap-4">

        <StatsCard
          title="Total Junctions"
          value={isStale ? "--" : junctions.length}
          icon={TrafficCone}
        />

        <StatsCard
          title="Online Controllers"
          value={isStale ? "--" : onlineControllers}
          icon={Cpu}
          color="text-emerald-400"
        />

        <StatsCard
          title="Active Transitions"
          value={isStale ? "--" : activeTransitions}
          icon={Workflow}
          color="text-amber-400"
        />

        <StatsCard
          title="Safety Alerts"
          value={isStale ? "--" : safetyAlerts}
          icon={ShieldAlert}
          color="text-red-400"
        />

      </div>

      <section>

        <h2 className="text-xl font-semibold
          text-white mb-4">
          Junction Monitoring
        </h2>

        {!isLoading &&
          !error &&
          junctions.length === 0 && (

          <div className="rounded-xl
            border border-dashed border-slate-700
            p-12 text-center text-slate-400">

            No junctions configured yet.

          </div>
        )}

        <div className="grid grid-cols-1
          lg:grid-cols-2 2xl:grid-cols-3 gap-5">

          {junctions.map((junction) => (
            <JunctionCard
              key={junction.id}
              junction={junction}
              controller={controllers.find(
                (controller) =>
                  controller.junction === junction.id,
              )}
              stale={isStale}
            />
          ))}

        </div>

      </section>

    </div>
  );
}
