import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import { StatusBadge } from "@/components/shared/status-badge";
import { JsonViewer } from "@/components/shared/json-viewer";
import { Loading, EmptyState } from "@/components/shared/loading";
import { formatDate, formatLatency } from "@/lib/utils";
import { Download, X, ChevronLeft, ChevronRight, SlidersHorizontal } from "lucide-react";
import type { AuditListResponse, AuditEvent } from "@/types";

export function AuditPage() {
  const [f, setF] = useState({ decision: "", server_id: "", tool_name: "", date_from: "", date_to: "" });
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<AuditEvent | null>(null);
  const limit = 25;

  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  Object.entries(f).forEach(([k, v]) => v && params.set(k, v));

  const { data, isLoading } = useQuery({
    queryKey: ["audit", params.toString()],
    queryFn: () => api.get<AuditListResponse>(`/api/v1/audit?${params}`),
    refetchInterval: 10_000,
  });

  const totalPages = data ? Math.ceil(data.total / limit) : 0;
  const currentPage = Math.floor(offset / limit) + 1;

  const filterInputCls = "h-8 rounded-md border border-slate-200 bg-white px-2.5 text-xs text-slate-700 placeholder-slate-400 transition focus:border-blue-400 focus:outline-none focus:ring-2 focus:ring-blue-500/10";

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Audit Log</h1>
          <p className="mt-1 text-sm text-slate-500">
            Policy decision history{data && <> — <span className="font-medium text-slate-700">{data.total}</span> events</>}
          </p>
        </div>
        <button onClick={() => {
          const p = new URLSearchParams(); Object.entries(f).forEach(([k, v]) => v && p.set(k, v));
          const token = localStorage.getItem("mcp_pro_token") ?? "";
          window.open(`/api/v1/audit/export?${p}&token=${token}`, "_blank");
        }} className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-600 transition hover:bg-slate-50">
          <Download className="h-3.5 w-3.5" /> Export CSV
        </button>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200/60 bg-white px-4 py-3 shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
        <SlidersHorizontal className="h-3.5 w-3.5 text-slate-400" />
        <select value={f.decision} onChange={e => { setF(p => ({ ...p, decision: e.target.value })); setOffset(0); }}
          className={filterInputCls}>
          <option value="">All decisions</option>
          <option value="allow">Allow</option>
          <option value="deny">Deny</option>
        </select>
        <input placeholder="Server ID" value={f.server_id}
          onChange={e => { setF(p => ({ ...p, server_id: e.target.value })); setOffset(0); }}
          className={`${filterInputCls} w-32`} />
        <input placeholder="Tool name" value={f.tool_name}
          onChange={e => { setF(p => ({ ...p, tool_name: e.target.value })); setOffset(0); }}
          className={`${filterInputCls} w-36`} />
        <input type="date" value={f.date_from} onChange={e => { setF(p => ({ ...p, date_from: e.target.value })); setOffset(0); }}
          className={filterInputCls} />
        <span className="text-xs text-slate-300">—</span>
        <input type="date" value={f.date_to} onChange={e => { setF(p => ({ ...p, date_to: e.target.value })); setOffset(0); }}
          className={filterInputCls} />
      </div>

      {/* Table */}
      {isLoading ? <Loading /> : !data?.items?.length ? (
        <EmptyState title="No audit events" description="Events appear when tool calls are processed through the gateway" />
      ) : (
        <>
          <div className="overflow-hidden rounded-xl border border-slate-200/60 bg-white shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
            <table className="w-full text-left">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/60">
                  {["Time", "Type", "Server", "Tool", "Decision", "Latency", "Reason"].map(h => (
                    <th key={h} className="px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-50">
                {data.items.map((e) => (
                  <tr key={e.id} onClick={() => setSelected(e)}
                    className="cursor-pointer table-row-hover">
                    <td className="whitespace-nowrap px-5 py-3 text-xs text-slate-500">{formatDate(e.created_at)}</td>
                    <td className="px-5 py-3 text-xs text-slate-500">{e.event_type}</td>
                    <td className="px-5 py-3 font-mono text-xs font-medium text-slate-700">{e.server_id ?? "—"}</td>
                    <td className="px-5 py-3 font-mono text-xs text-slate-500">{e.tool_name ?? "—"}</td>
                    <td className="px-5 py-3"><StatusBadge status={e.decision} /></td>
                    <td className="px-5 py-3 text-xs text-slate-500">{formatLatency(e.latency_ms)}</td>
                    <td className="max-w-[180px] truncate px-5 py-3 text-xs text-slate-400">{e.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Page {currentPage} of {totalPages}</span>
            <div className="flex gap-1">
              <button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - limit))}
                className="rounded-md border border-slate-200 p-1.5 transition hover:bg-slate-50 disabled:opacity-30">
                <ChevronLeft className="h-3.5 w-3.5" />
              </button>
              <button disabled={offset + limit >= (data?.total ?? 0)} onClick={() => setOffset(offset + limit)}
                className="rounded-md border border-slate-200 p-1.5 transition hover:bg-slate-50 disabled:opacity-30">
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </>
      )}

      {/* Detail modal */}
      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/20 backdrop-blur-sm">
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-slate-200 bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
              <div className="flex items-center gap-3">
                <StatusBadge status={selected.decision} />
                <h3 className="text-sm font-semibold text-slate-900">Event #{selected.id}</h3>
              </div>
              <button onClick={() => setSelected(null)} className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="p-6">
              <div className="grid grid-cols-2 gap-3">
                {[
                  ["Time", formatDate(selected.created_at)],
                  ["Type", selected.event_type],
                  ["Server", selected.server_id ?? "—"],
                  ["Tool", selected.tool_name ?? "—"],
                  ["Latency", formatLatency(selected.latency_ms)],
                  ["Reason", selected.reason],
                ].map(([k, v]) => (
                  <div key={k} className="rounded-lg border border-slate-100 bg-slate-50/50 px-3.5 py-3">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">{k}</p>
                    <p className="mt-1.5 break-words font-mono text-xs text-slate-700">{v}</p>
                  </div>
                ))}
              </div>
              <div className="mt-4">
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Details</p>
                <JsonViewer data={selected.details} maxHeight="240px" />
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
