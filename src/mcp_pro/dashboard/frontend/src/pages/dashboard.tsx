import { useQuery, useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import { queryClient } from "@/lib/query-client";
import { MetricCard } from "@/components/shared/metric-card";
import { StatusBadge } from "@/components/shared/status-badge";
import { Loading } from "@/components/shared/loading";
import { useToast } from "@/components/shared/toast";
import { formatDate, formatLatency, truncateHash } from "@/lib/utils";
import { Server as ServerIcon, Wrench, AlertTriangle, ShieldX, Activity, Play, CheckCircle2, ArrowRight, Hash, Clock, Layers, MonitorCheck } from "lucide-react";
import { Link } from "react-router-dom";
import type { Server, AuditListResponse, GatewayHealth, BomSnapshot } from "@/types";

export function DashboardPage() {
  const { toast } = useToast();

  const servers = useQuery({ queryKey: ["servers"],        queryFn: () => api.get<Server[]>("/api/v1/servers"),                         refetchInterval: 10_000 });
  const bom     = useQuery({ queryKey: ["bom-latest"],     queryFn: () => api.get<BomSnapshot|null>("/api/v1/bom/latest"),              refetchInterval: 10_000 });
  const audit   = useQuery({ queryKey: ["audit-recent"],   queryFn: () => api.get<AuditListResponse>("/api/v1/audit?limit=8&offset=0"), refetchInterval: 10_000 });
  const health  = useQuery({ queryKey: ["gateway-health"], queryFn: () => api.get<GatewayHealth>("/api/v1/gateway/health"),              refetchInterval: 10_000 });

  const generateBom = useMutation({
    mutationFn: () => api.post("/api/v1/bom/generate"),
    onSuccess: () => { toast("success", "BOM generated successfully"); queryClient.invalidateQueries({ queryKey: ["bom-latest"] }); },
    onError: (e) => toast("error", e.message),
  });
  const verifyBom = useMutation({
    mutationFn: () => api.post<{ passed: boolean }>("/api/v1/bom/verify"),
    onSuccess: (d) => toast(d.passed ? "success" : "error", d.passed ? "Verification passed" : "Drift detected"),
    onError: (e) => toast("error", e.message),
  });

  if (servers.isLoading) return <Loading />;

  const serverCount  = servers.data?.length ?? 0;
  const toolCount    = bom.data?.tools?.length ?? 0;
  const driftedCount = health.data?.drifted_servers?.length ?? 0;
  const deniedCount  = audit.data?.items?.filter(e => e.decision === "deny").length ?? 0;
  const gatewayUp    = health.data?.proxy_running ?? false;

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Dashboard</h1>
          <p className="mt-1 text-sm text-slate-500">MCP governance overview</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => generateBom.mutate()} disabled={generateBom.isPending}
            className="flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800 disabled:opacity-50">
            <Play className="h-3.5 w-3.5" />
            {generateBom.isPending ? "Generating..." : "Generate BOM"}
          </button>
          <button onClick={() => verifyBom.mutate()} disabled={verifyBom.isPending}
            className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50">
            <CheckCircle2 className="h-3.5 w-3.5" />
            {verifyBom.isPending ? "Verifying..." : "Verify BOM"}
          </button>
        </div>
      </div>

      {/* Metrics */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <MetricCard label="Servers"  value={serverCount}  icon={ServerIcon}    accent="primary" />
        <MetricCard label="Tools"    value={toolCount}    icon={Wrench}        accent="primary" />
        <MetricCard label="Drifted"  value={driftedCount} icon={AlertTriangle} accent={driftedCount > 0 ? "warn" : "ok"} />
        <MetricCard label="Denied"   value={deniedCount}  icon={ShieldX}       accent={deniedCount  > 0 ? "bad"  : "ok"} />
        <MetricCard label="Gateway"  value={gatewayUp ? "Running" : "Down"} icon={Activity} accent={gatewayUp ? "ok" : "bad"} />
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* BOM snapshot */}
        <div className="col-span-1 rounded-xl border border-slate-200/60 bg-white p-6 shadow-[0_1px_3px_rgba(0,0,0,0.04)] xl:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Current BOM Snapshot</h2>
            <Link to="/app/bom" className="flex items-center gap-1 text-xs font-medium text-blue-600 transition hover:text-blue-800">
              Explorer <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          {bom.data ? (
            <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                { label: "Hash",      value: truncateHash(bom.data.meta.canonical_hash), icon: Hash,         mono: true },
                { label: "Generated", value: formatDate(bom.data.meta.generated_at),     icon: Clock,        mono: false },
                { label: "Tools",     value: String(bom.data.tools.length),              icon: Wrench,       mono: false },
                { label: "Servers",   value: String(bom.data.servers.length),            icon: Layers,       mono: false },
              ].map(item => (
                <div key={item.label} className="rounded-lg border border-slate-100 bg-slate-50/50 px-3.5 py-3">
                  <div className="flex items-center gap-1.5">
                    <item.icon className="h-3 w-3 text-slate-400" />
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">{item.label}</p>
                  </div>
                  <p className={`mt-1.5 text-sm font-semibold text-slate-800 ${item.mono ? "font-mono text-blue-700" : ""}`}>{item.value}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-5 text-sm text-slate-400">No snapshot yet — click Generate BOM</p>
          )}
        </div>

        {/* Gateway status */}
        <div className="rounded-xl border border-slate-200/60 bg-white p-6 shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
          <h2 className="text-sm font-semibold text-slate-900">Gateway Status</h2>
          <div className="mt-5 space-y-2.5">
            {[
              { label: "Proxy",  icon: MonitorCheck, status: gatewayUp ? "running" : "offline", detail: gatewayUp ? "Healthy" : "Down" },
              { label: "Drift",  icon: AlertTriangle, status: driftedCount > 0 ? "drifted" : "ok", detail: driftedCount > 0 ? `${driftedCount} server(s)` : "Clean" },
              { label: "Policy", icon: ShieldX, status: "ok", detail: "Default: allow" },
            ].map(r => (
              <div key={r.label} className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50/50 px-3.5 py-3">
                <div className="flex items-center gap-2.5">
                  <r.icon className="h-3.5 w-3.5 text-slate-400" />
                  <span className="text-xs font-medium text-slate-700">{r.label}</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-[11px] text-slate-400">{r.detail}</span>
                  <StatusBadge status={r.status} />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Audit feed */}
      <div className="rounded-xl border border-slate-200/60 bg-white shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
        <div className="flex items-center justify-between px-6 py-4">
          <h2 className="text-sm font-semibold text-slate-900">Recent Audit Events</h2>
          <Link to="/app/audit" className="flex items-center gap-1 text-xs font-medium text-blue-600 transition hover:text-blue-800">
            View all <ArrowRight className="h-3 w-3" />
          </Link>
        </div>
        {audit.data?.items?.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="border-t border-slate-100 bg-slate-50/60">
                  {["Time","Server","Tool","Decision","Latency","Reason"].map(h => (
                    <th key={h} className="px-6 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-50">
                {audit.data.items.map((e) => (
                  <tr key={e.id} className="table-row-hover">
                    <td className="whitespace-nowrap px-6 py-3 text-xs text-slate-500">{formatDate(e.created_at)}</td>
                    <td className="px-6 py-3 font-mono text-xs font-medium text-slate-700">{e.server_id ?? "—"}</td>
                    <td className="px-6 py-3 font-mono text-xs text-slate-500">{e.tool_name ?? "—"}</td>
                    <td className="px-6 py-3"><StatusBadge status={e.decision} /></td>
                    <td className="px-6 py-3 text-xs text-slate-500">{formatLatency(e.latency_ms)}</td>
                    <td className="max-w-[200px] truncate px-6 py-3 text-xs text-slate-400">{e.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="border-t border-slate-100 px-6 py-10 text-center text-sm text-slate-400">
            No audit events yet
          </div>
        )}
      </div>
    </div>
  );
}
