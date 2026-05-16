import { useQuery, useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import { StatusBadge } from "@/components/shared/status-badge";
import { Loading, EmptyState } from "@/components/shared/loading";
import { useToast } from "@/components/shared/toast";
import { Search, KeyRound } from "lucide-react";
import type { AuthStatus } from "@/types";

export function AuthPage() {
  const { toast } = useToast();
  const { data: statuses, isLoading } = useQuery({
    queryKey: ["auth-status"],
    queryFn: () => api.get<AuthStatus[]>("/api/v1/auth/status"),
    refetchInterval: 15_000,
  });
  const discover = useMutation({
    mutationFn: (mcp_url: string) => api.post("/api/v1/auth/discovery", { mcp_url }),
    onSuccess: () => toast("success", "OAuth discovery completed"),
    onError: e => toast("error", e.message),
  });

  if (isLoading) return <Loading />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Authentication</h1>
        <p className="mt-1 text-sm text-slate-500">OAuth token status for upstream MCP servers</p>
      </div>

      {!statuses?.length ? (
        <EmptyState title="No servers configured" description="Add servers to see their authentication status" />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200/60 bg-white shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50/60">
                {["Server ID", "Auth Mode", "Token", "Expiry", "Actions"].map(h => (
                  <th key={h} className="px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-50">
              {statuses.map((s) => (
                <tr key={s.server_id} className="table-row-hover">
                  <td className="px-5 py-3.5">
                    <div className="flex items-center gap-2">
                      <KeyRound className="h-3.5 w-3.5 text-slate-400" />
                      <span className="font-mono text-sm font-semibold text-blue-600">{s.server_id}</span>
                    </div>
                  </td>
                  <td className="px-5 py-3.5">
                    <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-medium text-slate-600">{s.auth_mode}</span>
                  </td>
                  <td className="px-5 py-3.5"><StatusBadge status={s.has_token ? "ok" : "offline"} /></td>
                  <td className="px-5 py-3.5 text-xs text-slate-500">{s.token_expiry ?? "—"}</td>
                  <td className="px-5 py-3.5">
                    {s.auth_mode !== "none" && (
                      <button onClick={() => discover.mutate("http://localhost:8080/mcp")} disabled={discover.isPending}
                        className="flex items-center gap-1.5 rounded-md border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 transition hover:bg-slate-50 disabled:opacity-50">
                        <Search className="h-3 w-3" /> Discover
                      </button>
                    )}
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
