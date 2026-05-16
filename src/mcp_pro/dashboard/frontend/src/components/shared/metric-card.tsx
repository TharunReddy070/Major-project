import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

const styles = {
  ok:      { bg: "bg-emerald-500/8",  icon: "text-emerald-600", value: "text-emerald-700" },
  warn:    { bg: "bg-amber-500/8",    icon: "text-amber-600",   value: "text-amber-700" },
  bad:     { bg: "bg-red-500/8",      icon: "text-red-600",     value: "text-red-700" },
  primary: { bg: "bg-blue-500/8",     icon: "text-blue-600",    value: "text-slate-900" },
};

export function MetricCard({ label, value, icon: Icon, accent = "primary", sublabel }: {
  label: string; value: string | number; icon: LucideIcon;
  accent?: keyof typeof styles; sublabel?: string;
}) {
  const s = styles[accent];
  return (
    <div className="rounded-xl border border-slate-200/60 bg-white p-5 shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium text-slate-500">{label}</p>
          <p className={cn("mt-2 text-2xl font-semibold tabular-nums tracking-tight", s.value)}>{value}</p>
          {sublabel && <p className="mt-1 text-[11px] text-slate-400">{sublabel}</p>}
        </div>
        <div className={cn("rounded-lg p-2", s.bg)}>
          <Icon className={cn("h-4 w-4", s.icon)} />
        </div>
      </div>
    </div>
  );
}
