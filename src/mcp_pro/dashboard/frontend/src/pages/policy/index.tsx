import { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import { queryClient } from "@/lib/query-client";
import { StatusBadge } from "@/components/shared/status-badge";
import { Loading, EmptyState } from "@/components/shared/loading";
import { useToast } from "@/components/shared/toast";
import { Plus, Pencil, Trash2, X, ShieldCheck, ShieldX } from "lucide-react";
import type { PolicyConfig, PolicyRuleCreateRequest, PolicyRule } from "@/types";

export function PolicyPage() {
  const { toast } = useToast();
  const [showForm, setShowForm] = useState(false);
  const [editingRule, setEditingRule] = useState<PolicyRule | null>(null);

  const { data: policy, isLoading } = useQuery({
    queryKey: ["policy"], queryFn: () => api.get<PolicyConfig>("/api/v1/policy"), refetchInterval: 10_000,
  });
  const updateDefault = useMutation({
    mutationFn: (action: string) => api.put("/api/v1/policy/default-action", { action }),
    onSuccess: () => { toast("success", "Default action updated"); queryClient.invalidateQueries({ queryKey: ["policy"] }); },
    onError: e => toast("error", e.message),
  });
  const createRule = useMutation({
    mutationFn: (d: PolicyRuleCreateRequest) => api.post("/api/v1/policy/rules", d),
    onSuccess: () => { toast("success", "Rule created"); queryClient.invalidateQueries({ queryKey: ["policy"] }); setShowForm(false); },
    onError: e => toast("error", e.message),
  });
  const updateRule = useMutation({
    mutationFn: ({ id, ...d }: PolicyRuleCreateRequest & { id: number }) => api.put(`/api/v1/policy/rules/${id}`, d),
    onSuccess: () => { toast("success", "Rule updated"); queryClient.invalidateQueries({ queryKey: ["policy"] }); setEditingRule(null); setShowForm(false); },
    onError: e => toast("error", e.message),
  });
  const deleteRule = useMutation({
    mutationFn: (id: number) => api.del(`/api/v1/policy/rules/${id}`),
    onSuccess: () => { toast("success", "Rule deleted"); queryClient.invalidateQueries({ queryKey: ["policy"] }); },
    onError: e => toast("error", e.message),
  });

  if (isLoading) return <Loading />;
  const isAllow = policy?.default_action === "allow";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Policy</h1>
        <p className="mt-1 text-sm text-slate-500">Access control rules for MCP tool calls</p>
      </div>

      {/* Default action */}
      <div className="rounded-xl border border-slate-200/60 bg-white p-6 shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className={`rounded-lg p-2.5 ${isAllow ? "bg-emerald-500/8" : "bg-red-500/8"}`}>
              {isAllow
                ? <ShieldCheck className="h-5 w-5 text-emerald-600" />
                : <ShieldX className="h-5 w-5 text-red-600" />}
            </div>
            <div>
              <h3 className="text-sm font-semibold text-slate-800">Default Action</h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Unmatched tool calls are{" "}
                <strong className={isAllow ? "text-emerald-700" : "text-red-700"}>
                  {policy?.default_action?.toUpperCase()}ED
                </strong>{" "}by default
              </p>
            </div>
          </div>
          <div className="flex gap-1">
            {(["allow", "deny"] as const).map(action => (
              <button key={action} onClick={() => updateDefault.mutate(action)}
                className={`rounded-lg px-4 py-2 text-xs font-semibold uppercase tracking-wide transition ${
                  policy?.default_action === action
                    ? action === "allow"
                      ? "bg-emerald-600 text-white"
                      : "bg-red-600 text-white"
                    : "border border-slate-200 text-slate-500 hover:bg-slate-50 hover:text-slate-700"
                }`}>
                {action}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Rules */}
      <div className="rounded-xl border border-slate-200/60 bg-white shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
        <div className="flex items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <h3 className="text-sm font-semibold text-slate-900">Rules</h3>
            <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-500">
              {policy?.rules.length ?? 0}
            </span>
          </div>
          <button onClick={() => { setEditingRule(null); setShowForm(true); }}
            className="flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-slate-800">
            <Plus className="h-3.5 w-3.5" /> Add Rule
          </button>
        </div>

        {policy?.rules?.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="border-t border-slate-100 bg-slate-50/60">
                  {["#", "Action", "Server", "Tool", "Reason", ""].map(h => (
                    <th key={h} className="px-6 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-50">
                {policy.rules.map((rule, idx) => (
                  <tr key={rule.id} className="table-row-hover">
                    <td className="px-6 py-3 text-xs font-medium text-slate-400">{idx + 1}</td>
                    <td className="px-6 py-3"><StatusBadge status={rule.action} /></td>
                    <td className="px-6 py-3 font-mono text-xs font-medium text-slate-700">
                      {rule.server_id ?? <span className="italic text-slate-400">any</span>}
                    </td>
                    <td className="px-6 py-3 font-mono text-xs text-slate-500">
                      {rule.tool_name ?? <span className="italic text-slate-400">any</span>}
                    </td>
                    <td className="max-w-xs truncate px-6 py-3 text-xs text-slate-500">{rule.reason}</td>
                    <td className="px-6 py-3">
                      <div className="flex gap-1">
                        <button onClick={() => { setEditingRule(rule); setShowForm(true); }}
                          className="rounded-md p-1.5 text-slate-400 transition hover:bg-blue-50 hover:text-blue-600">
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button onClick={() => confirm("Delete rule?") && deleteRule.mutate(rule.id)}
                          className="rounded-md p-1.5 text-slate-400 transition hover:bg-red-50 hover:text-red-500">
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="border-t border-slate-100 p-4">
            <EmptyState title="No rules" description="The default action applies to all calls" />
          </div>
        )}
      </div>

      {showForm && (
        <RuleModal
          rule={editingRule}
          onClose={() => { setShowForm(false); setEditingRule(null); }}
          onSubmit={d => editingRule ? updateRule.mutate({ id: editingRule.id, ...d }) : createRule.mutate(d)}
          isPending={createRule.isPending || updateRule.isPending}
        />
      )}
    </div>
  );
}

function RuleModal({ rule, onClose, onSubmit, isPending }: {
  rule: PolicyRule | null; onClose: () => void;
  onSubmit: (d: PolicyRuleCreateRequest) => void; isPending: boolean;
}) {
  const [action, setAction] = useState(rule?.action ?? "deny");
  const [reason, setReason] = useState(rule?.reason ?? "");
  const [serverId, setServerId] = useState(rule?.server_id ?? "");
  const [toolName, setToolName] = useState(rule?.tool_name ?? "");

  const inputCls = "w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-800 placeholder-slate-400 transition focus:border-blue-400 focus:outline-none focus:ring-2 focus:ring-blue-500/10";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/20 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <h3 className="text-sm font-semibold text-slate-900">{rule ? "Edit Rule" : "New Policy Rule"}</h3>
          <button onClick={onClose} className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600">
            <X className="h-4 w-4" />
          </button>
        </div>
        <form onSubmit={e => { e.preventDefault(); onSubmit({ action, reason, server_id: serverId || null, tool_name: toolName || null }); }}
          className="space-y-4 p-6">
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">Action</label>
            <div className="flex gap-1">
              {(["allow", "deny"] as const).map(a => (
                <button type="button" key={a} onClick={() => setAction(a)}
                  className={`flex-1 rounded-lg py-2 text-xs font-semibold uppercase tracking-wide transition ${
                    action === a
                      ? a === "allow" ? "bg-emerald-600 text-white" : "bg-red-600 text-white"
                      : "border border-slate-200 text-slate-500 hover:bg-slate-50"}`}>
                  {a}
                </button>
              ))}
            </div>
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">Reason</label>
            <textarea required value={reason} onChange={e => setReason(e.target.value)} rows={2}
              placeholder="Why this rule exists..."
              className={`${inputCls} resize-none`} />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">
              Server ID <span className="font-normal text-slate-400">(optional)</span>
            </label>
            <input value={serverId} onChange={e => setServerId(e.target.value)}
              placeholder="Leave empty for all servers" className={inputCls} />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-600">
              Tool Name <span className="font-normal text-slate-400">(optional)</span>
            </label>
            <input value={toolName} onChange={e => setToolName(e.target.value)}
              placeholder="server__tool_name" className={inputCls} />
          </div>
          <div className="flex gap-2 pt-2">
            <button type="button" onClick={onClose}
              className="flex-1 rounded-lg border border-slate-200 py-2 text-sm font-medium text-slate-600 transition hover:bg-slate-50">
              Cancel
            </button>
            <button type="submit" disabled={isPending}
              className="flex-1 rounded-lg bg-slate-900 py-2 text-sm font-medium text-white transition hover:bg-slate-800 disabled:opacity-50">
              {isPending ? "Saving..." : rule ? "Update" : "Create Rule"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
