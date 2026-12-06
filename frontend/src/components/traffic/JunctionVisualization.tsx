import TrafficLight from "./TrafficLight";

import type {
  SignalConfiguration,
} from "../../types/junction";

interface Props {
  signals: SignalConfiguration;
  stale?: boolean;
}

export default function JunctionVisualization({
  signals,
  stale = false,
}: Props) {
  return (
    <div className="relative w-full max-w-72
      aspect-square mx-auto rounded-xl
      bg-slate-950 overflow-hidden">

      <div className="absolute left-[35%]
        w-[30%] h-full bg-slate-700" />

      <div className="absolute top-[35%]
        h-[30%] w-full bg-slate-700" />

      <div className="absolute left-1/2
        h-[35%] border-l-2 border-dashed
        border-slate-400" />

      <div className="absolute left-1/2
        bottom-0 h-[35%] border-l-2
        border-dashed border-slate-400" />

      <div className="absolute top-1/2
        w-[35%] border-t-2 border-dashed
        border-slate-400" />

      <div className="absolute top-1/2 right-0
        w-[35%] border-t-2 border-dashed
        border-slate-400" />

      <div className="absolute top-[35%]
        left-[35%] w-[30%] h-[30%]
        border border-dashed border-yellow-500/50
        flex items-center justify-center">

        <span className="text-[9px]
          text-slate-400 text-center">
          INTERLOCK
          <br />
          ZONE
        </span>

      </div>

      <div className="absolute top-2 right-[15%]">
        <TrafficLight
          signal={signals.NORTH}
          label="NORTH"
          stale={stale}
        />
      </div>

      <div className="absolute bottom-2 left-[15%]">
        <TrafficLight
          signal={signals.SOUTH}
          label="SOUTH"
          stale={stale}
        />
      </div>

      <div className="absolute top-[37%] right-2">
        <TrafficLight
          signal={signals.EAST}
          label="EAST"
          stale={stale}
        />
      </div>

      <div className="absolute top-[37%] left-2">
        <TrafficLight
          signal={signals.WEST}
          label="WEST"
          stale={stale}
        />
      </div>

      {stale && (
        <div className="absolute bottom-0
          left-0 right-0 bg-amber-950/90
          text-amber-300 text-center
          text-xs py-1">
          LAST REPORTED STATE
        </div>
      )}

    </div>
  );
}
