import type {
  JunctionMode,
} from "../../types/junction";

const styles: Record<JunctionMode, string> = {
  AUTOMATIC:
    "bg-emerald-950 text-emerald-400",
  MANUAL:
    "bg-blue-950 text-blue-400",
  EMERGENCY:
    "bg-red-950 text-red-400",
  DEGRADED:
    "bg-amber-950 text-amber-400",
  FAIL_SAFE:
    "bg-red-950 text-red-300",
};

export default function ModeBadge({
  mode,
}: {
  mode: JunctionMode;
}) {
  return (
    <span className={`px-2.5 py-1 rounded-md
      text-xs font-semibold ${
        styles[mode] ?? "bg-slate-800"
      }`}>
      {mode}
    </span>
  );
}
