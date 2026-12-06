import type { LucideIcon } from "lucide-react";

interface Props {
  title: string;
  value: number | string;
  icon: LucideIcon;
  color?: string;
}

export default function StatsCard({
  title,
  value,
  icon: Icon,
  color = "text-sky-400",
}: Props) {
  return (
    <div className="rounded-xl bg-slate-900
      border border-slate-800 p-5">

      <div className="flex justify-between
        items-center gap-3">

        <span className="text-sm text-slate-400">
          {title}
        </span>

        <Icon size={22} className={color} />

      </div>

      <p className={`mt-4 text-3xl
        font-bold ${color}`}>
        {value}
      </p>

    </div>
  );
}
