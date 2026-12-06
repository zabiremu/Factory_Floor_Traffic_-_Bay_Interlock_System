import { useEffect, useState } from "react";
import { Timer } from "lucide-react";

import type {
  JunctionState,
} from "../../types/junction";

interface Props {
  state: JunctionState;
  stale: boolean;
}

export default function TransitionCountdown({
  state,
  stale,
}: Props) {
  const [now, setNow] = useState(Date.now);

  useEffect(() => {
    const timer = setInterval(
      () => setNow(Date.now()),
      250,
    );

    return () => clearInterval(timer);
  }, []);

  if (stale) {
    return (
      <p className="text-xs text-amber-400">
        Transition timing unavailable: stale data
      </p>
    );
  }

  if (state.transition_phase === "IDLE") {
    return (
      <p className="text-xs text-slate-400">
        No active transition
      </p>
    );
  }

  if (!state.transition_deadline) {
    return (
      <p className="text-xs text-amber-400">
        Waiting for controller confirmation
      </p>
    );
  }

  const deadline = Date.parse(
    state.transition_deadline,
  );

  if (!Number.isFinite(deadline)) {
    return (
      <p className="text-xs text-amber-400">
        Invalid transition deadline
      </p>
    );
  }

  const remaining = Math.max(
    0,
    (deadline - now) / 1000,
  );

  return (
    <div className="flex items-center gap-2
      text-amber-400 text-sm">

      <Timer size={16} />

      {remaining > 0
        ? `${remaining.toFixed(1)}s remaining`
        : "Waiting for backend transition"}

    </div>
  );
}
