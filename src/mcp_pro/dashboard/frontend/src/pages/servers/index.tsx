import { useQuery, useMutation } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "@/lib/api-client";
import { queryClient } from "@/lib/query-client";
import { StatusBadge } from "@/components/shared/status-badge";
import { Loading, EmptyState } from "@/components/shared/loading";
import { useToast } from "@/components/shared/toast";
import { formatDate } from "@/lib/utils";
import { Plus, Trash2 } from "lucide-react";
import type { Server } from "@/types";

export function ServersPage() {
  const { toast } = useToast();
  const { data: servers, isLoading } = useQuery({
    queryKey: ["servers"], queryFn: () => api.get<Server[]>("/api/v1/servers"), refetchInterval: 10_000,
  });
  const deleteServer = useMutation({
    mutationFn: (id: string) => api.del(`/api/v1/servers/${id}`),
    onSuccess: () => { toast("success", "Server deleted"); queryClient.invalidateQueries({ queryKey: ["servers"] }); },
    onError: e => toast("error", e.message),
  });
  const toggleEnabled = useMutation({
    mutationFn: ({ id, enabled }: { id: string; enabled: boolean }) => api.put(`/api/v1/servers/${id}`, { enabled }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["servers"] }),
    onError: e => toast("error", e.message),
  });

  if (isLoading) return <Loading />;

  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Servers</h1>
          <p className="mt-1 text-sm text-slate-500">{servers?.length ?? 0} MCP server{servers?.length !== 1 ? "s" : ""} configured</p>
        </div>
        <Link to="/app/servers/new"
          className="flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800">
          <Plus className="h-4 w-4" /> Add Server
        </Link>
      </div>

      {!servers?.length ? (
        <EmptyState title="No servers configured" description="Add your first MCP server to get started" />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200/60 bg-white shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50/60">
                {["Status","Server ID","Name","Transport","Enabled","Updated",""].map(h => (
                  <th key={h} className="px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-50">
              {servers.map((srv) => (
                <tr key={srv.server_id} className="table-row-hover">
                  <td className="px-5 py-3.5"><StatusBadge status={srv.status ?? "unknown"} /></td>
                  <td className="px-5 py-3.5">
                    <Link to={`/app/servers/${srv.server_id}`}
                      className="font-mono text-sm font-semibold text-blue-600 transition hover:text-blue-800">
                      {srv.server_id}
                    </Link>
                  </td>
                  <td className="px-5 py-3.5 text-sm text-slate-700">{srv.name}</td>
                  <td className="px-5 py-3.5">
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium text-slate-600">
                      {(srv.config.transport as string) ?? "stdio"}
                    </span>
                  </td>
                  <td className="px-5 py-3.5">
                    <button onClick={() => toggleEnabled.mutate({ id: srv.server_id, enabled: !srv.enabled })}
                      className={`relative h-5 w-9 rounded-full transition-colors ${srv.enabled ? "bg-blue-600" : "bg-slate-200"}`}>
                      <span className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow-sm transition-all ${srv.enabled ? "left-[18px]" : "left-0.5"}`} />
                    </button>
                  </td>
                  <td className="px-5 py-3.5 text-xs text-slate-400">{formatDate(srv.updated_at)}</td>
                  <td className="px-5 py-3.5">
                    <button onClick={() => confirm(`Delete "${srv.server_id}"?`) && deleteServer.mutate(srv.server_id)}
                      className="rounded-md p-1.5 text-slate-300 transition hover:bg-red-50 hover:text-red-500">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
