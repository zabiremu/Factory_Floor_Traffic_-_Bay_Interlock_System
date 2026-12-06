import { useState, useRef } from "react";

import {
  ShieldAlert,
  SlidersHorizontal,
  LoaderCircle,
  CheckCircle2,
  AlertTriangle,
} from "lucide-react";

import type {
  Junction,
  TrafficPhase,
} from "../../types/junction";

import type {
  Controller,
} from "../../types/controller";

import {
  requestManualGreen,
  returnToAutomatic,
} from "../../api/commands";

import {
  normalizeAPIError,
} from "../../api/client";

import {
  signalsMatch,
} from "../../utils/signals";

interface Props {
  junction: Junction;
  controller?: Controller;
  stale: boolean;
}

type Action = "MANUAL" | "AUTOMATIC";

export default function ManualOverridePanel({
  junction,
  controller,
  stale,
}: Props) {

  const [phase, setPhase] =
    useState<TrafficPhase>("NS");

  const [reason, setReason] = useState("");

  const [busy, setBusy] = useState(false);

  const [error, setError] = useState("");

  const [success, setSuccess] = useState("");

  const [submittedVersion, setSubmittedVersion] =
    useState<number | null>(null);

  const requestLock = useRef(false);

  const state = junction.state;

  const awaitingRefresh =
    submittedVersion !== null &&
    state !== null &&
    state.version < submittedVersion;

  let blockedReason = "";

  if (stale) {
    blockedReason = "Live data unavailable.";
  } else if (!junction.is_active) {
    blockedReason = "Junction is inactive.";
  } else if (!state) {
    blockedReason = "Junction state unavailable.";
  } else if (controller?.status !== "ONLINE") {
    blockedReason = "Controller is not online.";
  } else if (
    state.mode !== "AUTOMATIC" &&
    state.mode !== "MANUAL"
  ) {
    blockedReason =
      `Commands blocked in ${state.mode} mode.`;
  } else if (state.transition_phase !== "IDLE") {
    blockedReason = "A transition is in progress.";
  } else if (!signalsMatch(
    state.desired_signals,
    state.actual_signals,
  )) {
    blockedReason = "Desired and actual states differ.";
  } else if (awaitingRefresh) {
    blockedReason = "Waiting for updated junction state.";
  }

  const validReason =
    reason.trim().length > 0 &&
    reason.trim().length <= 255;

  const disabled =
    busy ||
    Boolean(blockedReason) ||
    !validReason;

  async function submit(action: Action) {

    if (
      requestLock.current ||
      disabled ||
      !state
    ) return;

    if (
      action === "AUTOMATIC" &&
      state.mode !== "MANUAL"
    ) return;

    const expectedVersion = state.version;

    const actionLabel =
      action === "MANUAL"
        ? `Request ${phase} green`
        : "Return to automatic";

    const confirmed = window.confirm(
      `${actionLabel} for ${junction.name}?\n\n` +
      `Expected version: ${expectedVersion}\n` +
      `Reason: ${reason.trim()}\n\n` +
      "The backend will validate this request."
    );

    if (!confirmed) return;

    requestLock.current = true;

    setBusy(true);
    setError("");
    setSuccess("");

    try {

      const response =
        action === "MANUAL"
          ? await requestManualGreen(
              junction.id,
              phase,
              expectedVersion,
              reason.trim(),
            )
          : await returnToAutomatic(
              junction.id,
              expectedVersion,
              reason.trim(),
            );

      setSubmittedVersion(response.version);

      setSuccess(
        "Request accepted. Monitor the reported " +
        "junction state for confirmation."
      );

      setReason("");

    } catch (error) {

      const normalized = normalizeAPIError(error);

      if (normalized.status === 409) {
        setError(
          "Command rejected or state conflict. " +
          "Review the latest state before retrying. " +
          normalized.message
        );
      } else {
        setError(normalized.message);
      }

    } finally {

      requestLock.current = false;
      setBusy(false);

    }
  }

  return (
    <section className="border-t border-slate-800
      pt-4 space-y-4">

      <div className="flex items-center gap-2">

        <SlidersHorizontal
          size={18}
          className="text-sky-400"
        />

        <h3 className="text-sm font-semibold
          text-white">
          Manual Override
        </h3>

      </div>

      {blockedReason && (
        <div className="rounded-lg p-3
          bg-amber-950/40 border
          border-amber-800 text-amber-300
          text-xs flex items-start gap-2">

          <ShieldAlert size={16} />

          <span>{blockedReason}</span>

        </div>
      )}

      <fieldset
        disabled={busy || Boolean(blockedReason)}
        className="space-y-3 disabled:opacity-50"
      >

        <legend className="text-xs
          text-slate-400 mb-2">
          Requested phase
        </legend>

        <div className="grid grid-cols-2 gap-2">

          {(["NS", "EW"] as const).map((item) => (

            <button
              key={item}
              type="button"
              aria-pressed={phase === item}
              onClick={() => setPhase(item)}
              className={`rounded-lg border
                px-3 py-3 text-xs font-semibold ${
                  phase === item
                    ? "bg-blue-950 border-blue-500 text-blue-300"
                    : "bg-slate-950 border-slate-700 text-slate-400"
                }`}
            >
              {item === "NS"
                ? "North-South"
                : "East-West"}
            </button>

          ))}

        </div>

        <label
          htmlFor={`reason-${junction.id}`}
          className="block text-xs text-slate-400"
        >
          Operational reason
        </label>

        <textarea
          id={`reason-${junction.id}`}
          value={reason}
          onChange={(event) =>
            setReason(event.target.value)
          }
          maxLength={255}
          rows={2}
          placeholder="Enter override reason..."
          className="w-full resize-y rounded-lg
            bg-slate-950 border border-slate-700
            p-3 text-sm text-white
            outline-none focus:border-blue-500"
        />

        <p className="text-right text-xs
          text-slate-500">
          {reason.length}/255
        </p>

      </fieldset>

      <button
        type="button"
        disabled={disabled}
        onClick={() => void submit("MANUAL")}
        className="w-full rounded-lg bg-blue-600
          hover:bg-blue-500 text-white
          text-sm font-semibold py-3
          disabled:opacity-40 flex items-center
          justify-center gap-2"
      >

        {busy && (
          <LoaderCircle
            size={16}
            className="animate-spin"
          />
        )}

        {busy
          ? "Submitting..."
          : `Request ${phase} Green`}

      </button>

      <button
        type="button"
        disabled={
          disabled || state?.mode !== "MANUAL"
        }
        onClick={() => void submit("AUTOMATIC")}
        className="w-full rounded-lg
          border border-slate-600
          hover:bg-slate-800 text-slate-300
          text-sm py-3 disabled:opacity-40"
      >
        Return to Automatic
      </button>

      {success && (
        <div role="status"
          className="rounded-lg p-3
          bg-emerald-950/40 border
          border-emerald-800 text-emerald-300
          text-xs flex items-start gap-2">

          <CheckCircle2 size={16} />
          <span>{success}</span>

        </div>
      )}

      {error && (
        <div role="alert"
          className="rounded-lg p-3
          bg-red-950/40 border
          border-red-800 text-red-300
          text-xs flex items-start gap-2">

          <AlertTriangle size={16} />
          <span>{error}</span>

        </div>
      )}

      <p className="text-xs text-slate-500">
        Operator intent only. All signal changes
        require backend validation.
      </p>

    </section>
  );
}
