import type {
  SignalColor,
} from "../../types/junction";

interface TrafficLightProps {
  signal?: SignalColor;
  label: string;
  stale?: boolean;
}

const lights = [
  { color: "RED", active: "bg-red-500" },
  { color: "YELLOW", active: "bg-yellow-400" },
  { color: "GREEN", active: "bg-green-500" },
] as const;

export default function TrafficLight({
  signal,
  label,
  stale = false,
}: TrafficLightProps) {
  return (
    <div className="flex flex-col items-center gap-1">

      <span className="text-[10px]
        font-semibold text-slate-400">
        {label}
      </span>

      <div
        role="img"
        aria-label={`${label}: ${
          stale ? "Last reported " : ""
        }${signal ?? "Unknown"}`}
        className="bg-slate-950 border
          border-slate-600 rounded-lg p-1.5
          flex flex-col gap-1"
      >
        {lights.map((light) => (
          <span
            key={light.color}
            className={`w-4 h-4 rounded-full ${
              signal === light.color
                ? light.active
                : "bg-slate-800"
            } ${stale ? "opacity-40" : ""}`}
          />
        ))}
      </div>

      <span className="text-[10px] text-slate-400">
        {signal ?? "UNKNOWN"}
      </span>

    </div>
  );
}
