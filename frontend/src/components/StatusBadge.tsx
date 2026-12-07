import React from "react";

const STATUS_STYLES: Record<string, string> = {
  CREATED: "bg-slate-100 text-slate-700 border-slate-200",
  SCHEDULED: "bg-indigo-50 text-indigo-700 border-indigo-200",
  INITIATING: "bg-sky-50 text-sky-700 border-sky-200",
  RINGING: "bg-amber-50 text-amber-700 border-amber-200",
  ANSWERED: "bg-blue-50 text-blue-700 border-blue-200",
  IN_PROGRESS: "bg-blue-100 text-blue-800 border-blue-300 animate-pulse",
  COMPLETED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  FAILED: "bg-rose-50 text-rose-700 border-rose-200",
  BUSY: "bg-orange-50 text-orange-700 border-orange-200",
  NO_ANSWER: "bg-amber-50 text-amber-700 border-amber-200",
  CANCELLED: "bg-slate-100 text-slate-500 border-slate-200",
  positive: "bg-emerald-50 text-emerald-700 border-emerald-200",
  negative: "bg-rose-50 text-rose-700 border-rose-200",
  mixed: "bg-amber-50 text-amber-700 border-amber-200",
  neutral: "bg-slate-100 text-slate-700 border-slate-200",
  DELIVERED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  READ: "bg-teal-50 text-teal-700 border-teal-200",
  SENT: "bg-sky-50 text-sky-700 border-sky-200",
  ENQUEUED: "bg-indigo-50 text-indigo-700 border-indigo-200",
  PENDING: "bg-amber-50 text-amber-700 border-amber-200",
};

export const StatusBadge: React.FC<{ value?: string | null; label?: string }> = ({
  value,
  label,
}) => {
  if (!value) {
    return <span className="text-xs text-slate-400">—</span>;
  }
  const cls = STATUS_STYLES[value] || "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}
    >
      {label || value.replace(/_/g, " ")}
    </span>
  );
};
