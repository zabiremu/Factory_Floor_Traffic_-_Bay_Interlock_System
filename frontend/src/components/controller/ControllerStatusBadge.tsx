interface Props {
  status: string;
}

const styles: Record<string, string> = {
  ONLINE: "bg-emerald-950 text-emerald-400 border-emerald-800",
  OFFLINE: "bg-red-950 text-red-400 border-red-800",
  DEGRADED: "bg-amber-950 text-amber-400 border-amber-800",
  ACK: "bg-emerald-950 text-emerald-400 border-emerald-800",
  NACK: "bg-red-950 text-red-400 border-red-800",
  TIMEOUT: "bg-red-950 text-red-400 border-red-800",
  PENDING: "bg-blue-950 text-blue-400 border-blue-800",
};

export default function ControllerStatusBadge({
  status,
}: Props) {
  return (
    <span
      className={`inline-flex items-center rounded-full
        border px-2.5 py-1 text-xs font-semibold
        ${styles[status] ??
          "bg-slate-800 text-slate-400 border-slate-700"}`}
    >
      {status}
    </span>
  );
}
