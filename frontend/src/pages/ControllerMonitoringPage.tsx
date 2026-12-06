import { useState } from "react";

import {
  Cpu,
  Wifi,
  AlertTriangle,
} from "lucide-react";

import { useDashboardData } from "../hooks/useDashboardData";

import ControllerStatusBadge from "../components/controller/ControllerStatusBadge";

import ControllerCommandHistory from "../components/controller/ControllerCommandHistory";

export default function ControllerMonitoringPage() {

  const {
    controllers,
    junctions,
    isLoading,
    error,
    isStale,
  } = useDashboardData();

  const [selectedId, setSelectedId] =
    useState<number | null>(null);

  const selected =
    controllers.find(
      (controller) => controller.id === selectedId,
    ) ?? controllers[0];

  const online = controllers.filter(
    (controller) => controller.status === "ONLINE",
  ).length;

  const faulted = controllers.filter(
    (controller) => controller.status !== "ONLINE",
  ).length;

  const stats = [
    {
      label: "Total Controllers",
      value: controllers.length,
      icon: Cpu,
      color: "text-sky-400",
    },
    {
      label: "Online Controllers",
      value: online,
      icon: Wifi,
      color: "text-emerald-400",
    },
    {
      label: "Faulted Controllers",
      value: faulted,
      icon: AlertTriangle,
      color: "text-amber-400",
    },
  ];

  return (
    <div className="space-y-6">

      <div>
        <h1 className="text-2xl font-bold text-white">
          Controller Monitoring
        </h1>

        <p className="mt-1 text-sm text-slate-400">
          Monitor controller connectivity,
          acknowledgements and command history.
        </p>
      </div>

      {isStale && (
        <div className="rounded-lg border
          border-amber-800 bg-amber-950/40
          p-4 text-sm text-amber-300">

          Live controller data is unavailable.
          Displayed values may be outdated.

        </div>
      )}

      {error && (
        <div className="rounded-lg border
          border-red-800 bg-red-950/40
          p-4 text-sm text-red-300">

          Controller monitoring request failed.

        </div>
      )}

      <div className="grid grid-cols-1
        md:grid-cols-3 gap-4">

        {stats.map((item) => (

          <article
            key={item.label}
            className="rounded-xl border
              border-slate-800 bg-slate-900 p-5"
          >

            <item.icon
              size={24}
              className={item.color}
            />

            <p className="mt-3 text-sm text-slate-400">
              {item.label}
            </p>

            <p className={`mt-1 text-3xl
              font-bold ${item.color}`}>

              {isStale ? "-" : item.value}

            </p>

          </article>

        ))}

      </div>

      {isLoading && (
        <p className="text-slate-400">
          Loading controllers...
        </p>
      )}

      <div className="grid grid-cols-1
        lg:grid-cols-2 gap-4">

        {controllers.map((controller) => {

          const junction = junctions.find(
            (item) => item.id === controller.junction,
          );

          return (

            <button
              key={controller.id}
              type="button"
              aria-pressed={
                selected?.id === controller.id
              }
              onClick={() =>
                setSelectedId(controller.id)
              }
              className={`rounded-xl border
                bg-slate-900 p-5 text-left
                space-y-4 ${
                  selected?.id === controller.id
                    ? "border-sky-500"
                    : "border-slate-800"
                }`}
            >

              <div className="flex items-center
                justify-between gap-3">

                <div className="flex items-center gap-2">

                  <Cpu
                    size={20}
                    className="text-sky-400"
                  />

                  <span className="font-semibold
                    text-white">

                    {controller.name}

                  </span>

                </div>

                <ControllerStatusBadge
                  status={
                    isStale
                      ? "UNKNOWN"
                      : controller.status
                  }
                />

              </div>

              <div className="space-y-2 text-sm">

                <p className="text-slate-400">
                  Junction:
                  <span className="ml-2 text-white">
                    {junction?.name ??
                      `#${controller.junction}`}
                  </span>
                </p>

                <p className="text-slate-400">
                  Controller ID:
                  <span className="ml-2 text-white">
                    {controller.id}
                  </span>
                </p>

                <p className="text-slate-400">
                  Last ACK:
                  <span className="ml-2 text-white">

                    {controller.last_ack_at
                      ? new Date(
                          controller.last_ack_at,
                        ).toLocaleString()
                      : "Not received"}

                  </span>
                </p>

              </div>

              <p className="text-xs text-sky-400">
                View command history
              </p>

            </button>

          );
        })}

      </div>

      {selected && (

        <div className="space-y-3">

          <p className="text-sm text-slate-400">
            Selected controller: {selected.name}
          </p>

          <ControllerCommandHistory
            key={selected.id}
            controllerId={selected.id}
          />

        </div>

      )}

    </div>
  );
}
