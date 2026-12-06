import ManualOverridePanel from "./ManualOverridePanel";
import {
  AlertTriangle,
  MapPin,
  Cpu,
} from "lucide-react";

import type { Junction } from "../../types/junction";
import type { Controller } from "../../types/controller";

import {
  describeSignals,
  signalsMatch,
} from "../../utils/signals";

import ModeBadge from "./ModeBadge";
import TransitionCountdown from "./TransitionCountdown";

import JunctionVisualization
  from "../traffic/JunctionVisualization";

interface Props {
  junction: Junction;
  controller?: Controller;
  stale: boolean;
}

export default function JunctionCard({
  junction,
  controller,
  stale,
}: Props) {
  const state = junction.state;

  if (!state) {
    return (
      <article className="rounded-xl border
        border-amber-800 bg-slate-900 p-5">
        <h2 className="font-bold">
          {junction.name}
        </h2>
        <p className="text-amber-400 text-sm mt-3">
          Junction state unavailable
        </p>
      </article>
    );
  }

  const mismatch = !signalsMatch(
    state.desired_signals,
    state.actual_signals,
  );

  const fault =
    state.mode === "DEGRADED" ||
    state.mode === "FAIL_SAFE";

  const controllerOnline =
    controller?.status === "ONLINE";

  const uncertain =
    stale || fault || !controllerOnline ||
    !junction.is_active;

  return (
    <article className={`rounded-xl bg-slate-900
      border p-5 space-y-4 ${
        fault
          ? "border-red-800"
          : "border-slate-800"
      }`}>

      <div className="flex items-start
        justify-between gap-3">

        <div>
          <h2 className="text-lg font-bold
            text-white">
            {junction.name}
          </h2>

          <p className="text-xs text-slate-500">
            {junction.code}
          </p>
        </div>

        <ModeBadge mode={state.mode} />

      </div>

      <div className="flex items-center gap-2
        text-xs text-slate-400">

        <MapPin size={14} />
        {junction.location || "Location unspecified"}

      </div>

      {!junction.is_active && (
        <p className="text-xs text-amber-400">
          Junction inactive
        </p>
      )}

      {uncertain && (
        <div className="rounded-lg bg-amber-950/40
          border border-amber-800 p-3
          flex items-start gap-2
          text-amber-300 text-xs">

          <AlertTriangle size={16} />

          <span>
            Current physical signal state is not
            verified. Showing last reported values.
          </span>

        </div>
      )}

      <JunctionVisualization
        signals={state.actual_signals}
        stale={uncertain}
      />

      <div className="grid grid-cols-2 gap-2">

        <div className="bg-slate-950
          rounded-lg p-3">

          <p className="text-xs text-slate-500">
            Desired state
          </p>

          <p className="text-xs font-semibold
            text-sky-400 mt-2">
            {describeSignals(state.desired_signals)}
          </p>

        </div>

        <div className="bg-slate-950
          rounded-lg p-3">

          <p className="text-xs text-slate-500">
            Last reported actual
          </p>

          <p className="text-xs font-semibold
            text-slate-200 mt-2">
            {describeSignals(state.actual_signals)}
          </p>

        </div>

      </div>

      {mismatch && (
        <p className="text-xs text-amber-400
          flex items-center gap-2">

          <AlertTriangle size={14} />

          Desired and actual states differ

        </p>
      )}

      <div className="border-t
        border-slate-800 pt-3 space-y-3">

        <div className="flex justify-between
          text-sm">

          <span className="text-slate-400">
            Transition
          </span>

          <span className="font-semibold">
            {state.transition_phase}
          </span>

        </div>

        <TransitionCountdown
          state={state}
          stale={uncertain}
        />

        <div className="flex justify-between
          items-center text-sm">

          <span className="flex gap-2 items-center
            text-slate-400">
            <Cpu size={16} />
            Controller
          </span>

          <span className={
            stale
              ? "text-slate-500"
              : controllerOnline
              ? "text-emerald-400"
              : "text-red-400"
          }>
            {stale ? "LAST KNOWN: " : ""}
            {controller?.status ?? "UNASSIGNED"}
          </span>

        </div>

        <div className="flex justify-between
          text-xs text-slate-500">

          <span>State version</span>
          <span>v{state.version}</span>

        </div>

      </div>

          <ManualOverridePanel
        junction={junction}
        controller={controller}
        stale={stale}
      />
</article>
  );
}

