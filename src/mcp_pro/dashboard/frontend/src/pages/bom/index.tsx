import { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "@/lib/api-client";
import { queryClient } from "@/lib/query-client";
import { JsonViewer } from "@/components/shared/json-viewer";
import { Loading, EmptyState } from "@/components/shared/loading";
import { useToast } from "@/components/shared/toast";
import { truncateHash, formatDate } from "@/lib/utils";
import { Play, CheckCircle2, History, ChevronDown, ChevronRight } from "lucide-react";
import type { BomSnapshot, BomVerifyResult } from "@/types";

export function BomPage() {
  const { toast } = useToast();
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [tab, setTab] = useState<"tools" | "resources" | "templates" | "prompts">("tools");

  const { data: bom, isLoading } = useQuery({
    queryKey: ["bom-latest"],
    queryFn: () => api.get<BomSnapshot | null>("/api/v1/bom/latest"),
    refetchInterval: 10_000,
  });

  const generate = useMutation({
    mutationFn: () => api.post("/api/v1/bom/generate"),
    onSuccess: () => { toast("success", "BOM generated"); queryClient.invalidateQueries({ queryKey: ["bom-latest"] }); },
    onError: e => toast("error", e.message),
  });
  const verify = useMutation({
    mutationFn: () => api.post<BomVerifyResult>("/api/v1/bom/verify"),
    onSuccess: d => toast(d.passed ? "success" : "error", d.passed ? "No drift detected" : `Drift: ${d.drifted_servers.join(", ")}`),
    onError: e => toast("error", e.message),
  });

  if (isLoading) return <Loading />;

  const toggleTool = (name: string) => setExpanded(prev => {
    const n = new Set(prev); n.has(name) ? n.delete(name) : n.add(name); return n;
  });

  const toolsByServer = new Map<string, BomSnapshot["tools"]>();
  bom?.tools?.forEach(t => {
    const list = toolsByServer.get(t.server_id) ?? [];
    list.push(t);
    toolsByServer.set(t.server_id, list);
  });

  const tabs = [
    { key: "tools" as const, label: "Tools", count: bom?.tools?.length ?? 0 },
    { key: "resources" as const, label: "Resources", count: bom?.resources?.length ?? 0 },
    { key: "templates" as const, label: "Templates", count: bom?.resource_templates?.length ?? 0 },
    { key: "prompts" as const, label: "Prompts", count: bom?.prompts?.length ?? 0 },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">BOM Explorer</h1>
          <p className="mt-1 text-sm text-slate-500">Bill of Materials — snapshot of all MCP capabilities</p>
        </div>
        <Link to="/app/bom/history" className="flex items-center gap-1.5 text-xs font-medium text-blue-600 transition hover:text-blue-800">
          <History className="h-3.5 w-3.5" /> History
        </Link>
      </div>

      {/* Meta bar */}
      {bom ? (
        <div className="flex flex-wrap items-center gap-6 rounded-xl border border-slate-200/60 bg-white px-6 py-4 shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
          <div className="text-xs">
            <span className="font-medium text-slate-400">Hash </span>
            <span className="font-mono font-semibold text-blue-600">{truncateHash(bom.meta.canonical_hash)}</span>
          </div>
          <div className="text-xs">
            <span className="font-medium text-slate-400">Generated </span>
            <span className="font-medium text-slate-700">{formatDate(bom.meta.generated_at)}</span>
          </div>
          <div className="text-xs">
            <span className="font-medium text-slate-400">Version </span>
            <span className="font-medium text-slate-700">{bom.meta.generator_version}</span>
          </div>
          <div className="ml-auto flex gap-2">
            <button onClick={() => generate.mutate()} disabled={generate.isPending}
              className="flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-slate-800 disabled:opacity-50">
              <Play className="h-3.5 w-3.5" />
              {generate.isPending ? "Generating..." : "Generate"}
            </button>
            <button onClick={() => verify.mutate()} disabled={verify.isPending}
              className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50">
              <CheckCircle2 className="h-3.5 w-3.5" />
              {verify.isPending ? "Verifying..." : "Verify"}
            </button>
          </div>
        </div>
      ) : (
        <EmptyState title="No BOM snapshot" description="Click Generate to collect a snapshot from live servers" />
      )}

      {bom && (
        <>
          {/* Tabs */}
          <div className="flex gap-0 border-b border-slate-200">
            {tabs.map(t => (
              <button key={t.key} onClick={() => setTab(t.key)}
                className={`border-b-2 px-5 py-2.5 text-sm font-medium transition-colors ${
                  tab === t.key
                    ? "border-slate-900 text-slate-900"
                    : "border-transparent text-slate-400 hover:text-slate-700"
                }`}>
                {t.label}
                <span className={`ml-1.5 rounded-md px-1.5 py-0.5 text-[11px] font-semibold ${
                  tab === t.key ? "bg-slate-100 text-slate-700" : "bg-slate-50 text-slate-400"
                }`}>{t.count}</span>
              </button>
            ))}
          </div>

          {/* Content */}
          <div className="rounded-xl border border-slate-200/60 bg-white shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
            {tab === "tools" && (
              <div className="divide-y divide-slate-100">
                {Array.from(toolsByServer.entries()).map(([serverId, tools]) => (
                  <div key={serverId} className="p-5">
                    <div className="mb-3 flex items-center gap-2.5">
                      <span className="rounded-md bg-blue-50 px-2.5 py-1 font-mono text-xs font-bold text-blue-700">{serverId}</span>
                      <span className="text-xs text-slate-400">{tools.length} tool{tools.length !== 1 ? "s" : ""}</span>
                    </div>
                    <div className="space-y-0.5">
                      {tools.map(tool => (
                        <div key={tool.namespaced_name}>
                          <button onClick={() => toggleTool(tool.namespaced_name)}
                            className="flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left transition hover:bg-slate-50">
                            {expanded.has(tool.namespaced_name)
                              ? <ChevronDown className="h-3.5 w-3.5 shrink-0 text-blue-600" />
                              : <ChevronRight className="h-3.5 w-3.5 shrink-0 text-slate-400" />}
                            <span className="font-mono text-sm font-semibold text-slate-800">{tool.original_name}</span>
                            {tool.description && (
                              <span className="ml-2 truncate text-xs text-slate-500">{tool.description}</span>
                            )}
                          </button>
                          {expanded.has(tool.namespaced_name) && (
                            <div className="mb-2 ml-6 mt-1">
                              <JsonViewer data={tool.input_schema} maxHeight="220px" />
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
                {toolsByServer.size === 0 && <p className="p-5 text-sm text-slate-400">No tools found</p>}
              </div>
            )}
            {tab === "resources" && (
              <div className="p-5">
                {!bom.resources.length ? <p className="text-sm text-slate-400">No resources</p> : (
                  <div className="space-y-2">
                    {bom.resources.map((r, i) => (
                      <div key={i} className="flex items-center gap-2 rounded-lg border border-slate-100 bg-slate-50/50 px-3.5 py-2.5 text-sm">
                        <span className="font-mono font-semibold text-blue-700">{r.server_id}</span>
                        <span className="text-slate-300">/</span>
                        <span className="font-mono text-slate-800">{r.uri}</span>
                        {r.description && <span className="ml-2 text-xs text-slate-500">{r.description}</span>}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
            {tab === "templates" && (
              <div className="p-5">
                {!bom.resource_templates.length ? <p className="text-sm text-slate-400">No resource templates</p> : (
                  <div className="space-y-2">
                    {bom.resource_templates.map((r, i) => (
                      <div key={i} className="flex items-center gap-2 rounded-lg border border-slate-100 bg-slate-50/50 px-3.5 py-2.5 text-sm">
                        <span className="font-mono font-semibold text-blue-700">{r.server_id}</span>
                        <span className="text-slate-300">/</span>
                        <span className="font-mono text-slate-800">{r.uri_template}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
            {tab === "prompts" && (
              <div className="p-5">
                {!bom.prompts.length ? <p className="text-sm text-slate-400">No prompts</p> : (
                  <div className="space-y-2">
                    {bom.prompts.map((p, i) => (
                      <div key={i} className="flex items-center gap-2 rounded-lg border border-slate-100 bg-slate-50/50 px-3.5 py-2.5 text-sm">
                        <span className="font-mono font-semibold text-blue-700">{p.server_id}</span>
                        <span className="text-slate-300">/</span>
                        <span className="font-mono text-slate-800">{p.name}</span>
                        {p.description && <span className="ml-2 text-xs text-slate-500">{p.description}</span>}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
