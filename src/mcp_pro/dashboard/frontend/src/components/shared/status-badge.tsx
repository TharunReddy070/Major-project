import { cn } from "@/lib/utils";

const variants: Record<string, string> = {
  allow:   "bg-emerald-50 text-emerald-700",
  ok:      "bg-emerald-50 text-emerald-700",
  online:  "bg-emerald-50 text-emerald-700",
  running: "bg-emerald-50 text-emerald-700",
  passed:  "bg-emerald-50 text-emerald-700",
  drifted: "bg-amber-50   text-amber-700",
  warn:    "bg-amber-50   text-amber-700",
  deny:    "bg-red-50     text-red-700",
  offline: "bg-red-50     text-red-700",
  error:   "bg-red-50     text-red-700",
  failed:  "bg-red-50     text-red-700",
  unknown: "bg-slate-50   text-slate-500",
};

const dotColors: Record<string, string> = {
  allow: "bg-emerald-500", ok: "bg-emerald-500", online: "bg-emerald-500", running: "bg-emerald-500", passed: "bg-emerald-500",
  drifted: "bg-amber-500", warn: "bg-amber-500",
  deny: "bg-red-500", offline: "bg-red-500", error: "bg-red-500", failed: "bg-red-500",
};

export function StatusBadge({ status, className }: { status: string; className?: string }) {
  const key = status.toLowerCase();
  const variant = variants[key] ?? variants.unknown;
  const dot = dotColors[key];

  return (
    <span className={cn(
      "inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-[11px] font-semibold",
      variant, className
    )}>
      {dot && <span className={cn("h-1.5 w-1.5 rounded-full", dot)} />}
      {status}
    </span>
  );
}
