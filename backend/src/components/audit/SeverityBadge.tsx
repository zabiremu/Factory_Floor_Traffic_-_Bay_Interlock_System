interface Props {
  severity: string;
}

const styles: Record<string, string> = {
  INFO: "bg-blue-950 text-blue-400 border-blue-800",
  WARNING: "bg-amber-950 text-amber-400 border-amber-800",
  ERROR: "bg-red-950 text-red-400 border-red-800",
  CRITICAL: "bg-red-900 text-red-200 border-red-600",
};

export default function SeverityBadge({
  severity,
}: Props) {
  return (
    <span
      className={`inline-flex rounded-full border
        px-2.5 py-1 text-xs font-semibold
        ${styles[severity] ??
          "bg-slate-800 text-slate-400 border-slate-700"}`}
    >
      {severity}
    </span>
  );
}
