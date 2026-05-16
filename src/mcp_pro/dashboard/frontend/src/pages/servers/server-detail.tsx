import { useQuery, useMutation } from "@tanstack/react-query";
import { useParams, Link } from "react-router-dom";
import { api } from "@/lib/api-client";
import { StatusBadge } from "@/components/shared/status-badge";
import { JsonViewer } from "@/components/shared/json-viewer";
import { Loading } from "@/components/shared/loading";
import { useToast } from "@/components/shared/toast";
import { ArrowLeft, Wifi, WifiOff, Server, KeyRound, User } from "lucide-react";
import type { Server as ServerType, ServerTestResult } from "@/types";

export function ServerDetailPage() {
  const { serverId } = useParams<{ serverId: string }>();
  const { toast } = useToast();

  const { data: server, isLoading } = useQuery({
    queryKey: ["server", serverId],
    queryFn: () => api.get<ServerType>(`/api/v1/servers/${serverId}`),
  });

  const testConn = useMutation({
    mutationFn: () => api.post<ServerTestResult>(`/api/v1/servers/${serverId}/test`),
    onSuccess: d => toast(d.reachable ? "success" : "error", d.message),
    onError: e => toast("error", e.message),
  });

  if (isLoading) return <Loading />;
  if (!server) return <p className="py-10 text-center text-sm text-slate-400">Server not found</p>;

  const config = server.config as Record<string, unknown>;
  const authConfig = config.auth as Record<string, unknown> | undefined;
  const authMode = (authConfig?.mode as string) ?? "none";

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <Link to="/app/servers" className="rounded-md p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600">
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <div className="flex-1">
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{server.name}</h1>
            <StatusBadge status={server.status ?? "unknown"} />
          </div>
          <p className="mt-0.5 font-mono text-sm text-slate-500">{server.server_id}</p>
        </div>
        <button onClick={() => testConn.mutate()} disabled={testConn.isPending}
          className="flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800 disabled:opacity-50">
          {testConn.isPending
            ? <><Wifi className="h-4 w-4 animate-pulse" /> Testing...</>
            : <><Wifi className="h-4 w-4" /> Test Connectivity</>}
        </button>
      </div>

      {/* Test result */}
      {testConn.data && (
        <div className={`flex items-center gap-2 rounded-lg px-4 py-3 text-sm font-medium ${
          testConn.data.reachable ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"
        }`}>
          {testConn.data.reachable ? <Wifi className="h-4 w-4" /> : <WifiOff className="h-4 w-4" />}
          {testConn.data.message}
        </div>
      )}

      {/* Info grid */}
      <div className="grid grid-cols-3 gap-4">
        {[
          { label: "Transport", value: (config.transport as string) ?? "stdio", icon: Server },
          { label: "Auth Mode", value: authMode, icon: KeyRound },
          { label: "Owner", value: (config.owner as string) ?? "—", icon: User },
        ].map(item => (
          <div key={item.label} className="rounded-xl border border-slate-200/60 bg-white p-5 shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
            <div className="flex items-center gap-2">
              <item.icon className="h-3.5 w-3.5 text-slate-400" />
              <p className="text-xs font-medium text-slate-400">{item.label}</p>
            </div>
            <p className="mt-2 font-mono text-sm font-semibold text-slate-800">{item.value}</p>
          </div>
        ))}
      </div>

      {/* Auth details */}
      {authMode !== "none" && authConfig && (
        <div className="rounded-xl border border-slate-200/60 bg-white shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
          <div className="border-b border-slate-100 px-5 py-3.5">
            <h3 className="text-sm font-semibold text-slate-800">Authentication Details</h3>
          </div>
          <div className="p-5">
            <JsonViewer data={authConfig} maxHeight="200px" />
          </div>
        </div>
      )}

      {/* Full config */}
      <div className="rounded-xl border border-slate-200/60 bg-white shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
        <div className="border-b border-slate-100 px-5 py-3.5">
          <h3 className="text-sm font-semibold text-slate-800">Configuration</h3>
        </div>
        <div className="p-5">
          <JsonViewer data={server.config} maxHeight="300px" />
        </div>
      </div>

      {/* Runtime details */}
      {server.runtime_details && (
        <div className="rounded-xl border border-slate-200/60 bg-white shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
          <div className="border-b border-slate-100 px-5 py-3.5">
            <h3 className="text-sm font-semibold text-slate-800">Runtime Details</h3>
          </div>
          <div className="p-5">
            <JsonViewer data={server.runtime_details} maxHeight="200px" />
          </div>
        </div>
      )}
    </div>
  );
}
