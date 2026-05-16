import { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import { Loading } from "@/components/shared/loading";
import { useToast } from "@/components/shared/toast";
import { CheckCircle2, XCircle, RefreshCw } from "lucide-react";
import type { ConfigValidationResult } from "@/types";

type ConfigType = "servers" | "policy";

export function ConfigPage() {
  const { toast } = useToast();
  const [activeTab, setActiveTab] = useState<ConfigType>("servers");
  const [content, setContent] = useState("");
  const [result, setResult] = useState<ConfigValidationResult | null>(null);

  const serversConfig = useQuery({ queryKey: ["config-servers"], queryFn: () => api.get<{ path: string; content: string }>("/api/v1/config/servers") });
  const policyConfig = useQuery({ queryKey: ["config-policy"], queryFn: () => api.get<{ path: string; content: string }>("/api/v1/config/policy") });

  const validate = useMutation({
    mutationFn: (data: { content: string; config_type: ConfigType }) =>
      api.post<ConfigValidationResult>("/api/v1/config/validate", data),
    onSuccess: r => { setResult(r); if (r.valid) toast("success", "Configuration is valid"); },
    onError: e => toast("error", e.message),
  });

  function loadCurrent() {
    const d = activeTab === "servers" ? serversConfig.data : policyConfig.data;
    if (d) { setContent(d.content); setResult(null); }
  }

  if (serversConfig.isLoading || policyConfig.isLoading) return <Loading />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Config Validator</h1>
        <p className="mt-1 text-sm text-slate-500">Validate YAML configurations before applying</p>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-slate-200">
        {(["servers", "policy"] as const).map(tab => (
          <button key={tab} onClick={() => { setActiveTab(tab); setResult(null); setContent(""); }}
            className={`border-b-2 px-5 py-2.5 text-sm font-medium transition-colors ${
              activeTab === tab ? "border-slate-900 text-slate-900" : "border-transparent text-slate-400 hover:text-slate-700"
            }`}>
            {tab === "servers" ? "Servers Config" : "Policy Config"}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* Editor */}
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">YAML Content</span>
            <button onClick={loadCurrent}
              className="flex items-center gap-1.5 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 transition hover:bg-slate-50">
              <RefreshCw className="h-3 w-3" /> Load Current
            </button>
          </div>
          <textarea value={content} onChange={e => { setContent(e.target.value); setResult(null); }} rows={22}
            placeholder={`Paste your ${activeTab}.yaml content here...`}
            className="w-full rounded-xl border border-slate-200 bg-white p-4 font-mono text-xs leading-relaxed text-slate-700 transition focus:border-blue-400 focus:outline-none focus:ring-2 focus:ring-blue-500/10" />
          <button onClick={() => validate.mutate({ content, config_type: activeTab })}
            disabled={!content || validate.isPending}
            className="rounded-lg bg-slate-900 px-5 py-2 text-sm font-medium text-white transition hover:bg-slate-800 disabled:opacity-50">
            {validate.isPending ? "Validating..." : "Validate"}
          </button>
        </div>

        {/* Result */}
        <div className="rounded-xl border border-slate-200/60 bg-white p-6 shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
          <h3 className="text-sm font-semibold text-slate-900">Validation Result</h3>
          {result ? (
            <div className="mt-4">
              {result.valid ? (
                <div className="flex items-center gap-2.5 rounded-lg bg-emerald-50 px-4 py-3 text-emerald-700">
                  <CheckCircle2 className="h-5 w-5 text-emerald-500" />
                  <span className="text-sm font-medium">Valid — no errors found</span>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="flex items-center gap-2.5 rounded-lg bg-red-50 px-4 py-3 text-red-700">
                    <XCircle className="h-5 w-5 text-red-500" />
                    <span className="text-sm font-medium">{result.errors.length} error(s) found</span>
                  </div>
                  <div className="space-y-2">
                    {result.errors.map((err, i) => (
                      <div key={i} className="rounded-lg border border-red-100 bg-red-50 p-3">
                        <p className="font-mono text-xs font-semibold text-red-700">{err.field}</p>
                        <p className="mt-1 text-xs text-slate-600">{err.message}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <p className="mt-4 text-sm text-slate-400">Paste YAML and click Validate</p>
          )}

          {(activeTab === "servers" ? serversConfig.data : policyConfig.data) && (
            <div className="mt-6 border-t border-slate-100 pt-4">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Current file</p>
              <p className="mt-1 break-all font-mono text-xs text-slate-600">
                {(activeTab === "servers" ? serversConfig.data : policyConfig.data)?.path}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
