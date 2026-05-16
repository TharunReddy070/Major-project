import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { useNavigate, Link } from "react-router-dom";
import { api } from "@/lib/api-client";
import { queryClient } from "@/lib/query-client";
import { useToast } from "@/components/shared/toast";
import { ArrowLeft, Plus, Trash2, Eye, EyeOff } from "lucide-react";
import type { ServerCreateRequest } from "@/types";

type AuthMode = "none" | "bearer_env" | "oauth_client_credentials" | "oauth_authorization_code";

interface EnvRow { key: string; value: string; id: number }

const inputCls =
  "w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-800 placeholder-slate-400 transition focus:border-blue-400 focus:outline-none focus:ring-2 focus:ring-blue-500/10";
const selectCls =
  "w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-800 transition focus:border-blue-400 focus:outline-none focus:ring-2 focus:ring-blue-500/10";
const labelCls = "mb-1.5 block text-xs font-semibold text-slate-600";

export function ServerFormPage() {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [form, setForm] = useState<ServerCreateRequest>({
    server_id: "", name: "", transport: "stdio", command: "npx", args: [], description: "", owner: "platform",
  });
  const [argsInput, setArgsInput] = useState("-y @modelcontextprotocol/server-memory");
  const [envRows, setEnvRows] = useState<EnvRow[]>([]);
  const [hiddenValues, setHiddenValues] = useState<Set<number>>(new Set());
  const [authMode, setAuthMode] = useState<AuthMode>("none");
  const [authFields, setAuthFields] = useState({
    token_env: "",
    token_url: "",
    client_id_env: "",
    client_secret_env: "",
    scope: "",
    mcp_url: "",
    redirect_uri: "",
    refresh_on_start: true,
  });
  let nextId = envRows.length;

  function addEnvRow() {
    setEnvRows(r => [...r, { key: "", value: "", id: nextId++ }]);
  }
  function removeEnvRow(id: number) {
    setEnvRows(r => r.filter(row => row.id !== id));
    setHiddenValues(s => { const n = new Set(s); n.delete(id); return n; });
  }
  function updateEnvRow(id: number, field: "key" | "value", val: string) {
    setEnvRows(r => r.map(row => row.id === id ? { ...row, [field]: val } : row));
  }
  function toggleHide(id: number) {
    setHiddenValues(s => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n; });
  }

  const createServer = useMutation({
    mutationFn: (data: ServerCreateRequest) => api.post("/api/v1/servers", data),
    onSuccess: () => { toast("success", "Server created"); queryClient.invalidateQueries({ queryKey: ["servers"] }); navigate("/app/servers"); },
    onError: e => toast("error", e.message),
  });

  function buildAuth(): Record<string, unknown> {
    if (authMode === "none") return { mode: "none" };
    if (authMode === "bearer_env") return { mode: "bearer_env", token_env: authFields.token_env };
    if (authMode === "oauth_client_credentials") return {
      mode: "oauth_client_credentials",
      oauth_client_credentials: {
        token_url: authFields.token_url,
        client_id_env: authFields.client_id_env,
        client_secret_env: authFields.client_secret_env,
        scope: authFields.scope || null,
      },
    };
    return {
      mode: "oauth_authorization_code",
      oauth_authorization_code: {
        mcp_url: authFields.mcp_url || null,
        redirect_uri: authFields.redirect_uri || null,
        refresh_on_start: authFields.refresh_on_start,
      },
    };
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const env: Record<string, string> = {};
    envRows.forEach(row => { if (row.key.trim()) env[row.key.trim()] = row.value; });
    createServer.mutate({
      ...form,
      args: argsInput.split(/\s+/).filter(Boolean),
      env,
      auth: buildAuth(),
    });
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="flex items-center gap-3">
        <Link to="/app/servers" className="rounded-md p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600">
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Add Server</h1>
          <p className="mt-0.5 text-sm text-slate-500">Register a new MCP server with the gateway</p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        {/* Basic */}
        <Section title="Basic Configuration">
          <Field label="Server ID" hint="lowercase letters, numbers, hyphens">
            <input required pattern="^[a-z0-9-]+$" value={form.server_id}
              onChange={e => setForm({ ...form, server_id: e.target.value })}
              placeholder="my-mcp-server" className={inputCls} />
          </Field>
          <Field label="Display Name">
            <input required value={form.name} onChange={e => setForm({ ...form, name: e.target.value })}
              placeholder="My MCP Server" className={inputCls} />
          </Field>
          <Field label="Transport">
            <div className="flex gap-1">
              {(["stdio", "http"] as const).map(t => (
                <button type="button" key={t}
                  onClick={() => setForm({ ...form, transport: t })}
                  className={`flex-1 rounded-lg py-2 text-sm font-medium transition ${
                    form.transport === t
                      ? "bg-slate-900 text-white"
                      : "border border-slate-200 text-slate-500 hover:bg-slate-50 hover:text-slate-700"
                  }`}>
                  {t === "stdio" ? "STDIO" : "HTTP"}
                </button>
              ))}
            </div>
            <p className="mt-1.5 text-[11px] text-slate-400">
              {form.transport === "stdio"
                ? "Launch a local process via npx/node command"
                : "Connect to a remote MCP server over HTTP"}
            </p>
          </Field>
        </Section>

        {/* Transport config */}
        <Section title={form.transport === "stdio" ? "Process Configuration" : "HTTP Configuration"}>
          {form.transport === "stdio" ? (
            <>
              <Field label="Command">
                <input value={form.command ?? ""} onChange={e => setForm({ ...form, command: e.target.value })}
                  placeholder="npx" className={inputCls} />
              </Field>
              <Field label="Arguments" hint="space-separated">
                <input value={argsInput} onChange={e => setArgsInput(e.target.value)}
                  placeholder="-y @modelcontextprotocol/server-memory" className={inputCls} />
              </Field>
            </>
          ) : (
            <Field label="Server URL">
              <input required value={form.url ?? ""} onChange={e => setForm({ ...form, url: e.target.value })}
                placeholder="http://localhost:9090/mcp" className={inputCls} />
            </Field>
          )}
        </Section>

        {/* Auth — only for HTTP transport */}
        {form.transport === "http" && (
          <Section title="Authentication" subtitle="Configure how the gateway authenticates with this server">
            <Field label="Auth Mode">
              <select value={authMode} onChange={e => setAuthMode(e.target.value as AuthMode)} className={selectCls}>
                <option value="none">None</option>
                <option value="bearer_env">Bearer Token (from env variable)</option>
                <option value="oauth_client_credentials">OAuth 2.0 — Client Credentials</option>
                <option value="oauth_authorization_code">OAuth 2.0 — Authorization Code (PKCE)</option>
              </select>
            </Field>

            {authMode === "bearer_env" && (
              <Field label="Token Environment Variable" hint="name of the env var containing the bearer token">
                <input required value={authFields.token_env}
                  onChange={e => setAuthFields({ ...authFields, token_env: e.target.value })}
                  placeholder="MCP_SERVER_TOKEN" className={`${inputCls} font-mono`} />
              </Field>
            )}

            {authMode === "oauth_client_credentials" && (
              <>
                <Field label="Token URL" hint="OAuth token endpoint">
                  <input required value={authFields.token_url}
                    onChange={e => setAuthFields({ ...authFields, token_url: e.target.value })}
                    placeholder="https://auth.example.com/oauth/token" className={inputCls} />
                </Field>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="Client ID Env Var">
                    <input required value={authFields.client_id_env}
                      onChange={e => setAuthFields({ ...authFields, client_id_env: e.target.value })}
                      placeholder="OAUTH_CLIENT_ID" className={`${inputCls} font-mono`} />
                  </Field>
                  <Field label="Client Secret Env Var">
                    <input required value={authFields.client_secret_env}
                      onChange={e => setAuthFields({ ...authFields, client_secret_env: e.target.value })}
                      placeholder="OAUTH_CLIENT_SECRET" className={`${inputCls} font-mono`} />
                  </Field>
                </div>
                <Field label="Scope" hint="optional, space-separated">
                  <input value={authFields.scope}
                    onChange={e => setAuthFields({ ...authFields, scope: e.target.value })}
                    placeholder="read write" className={inputCls} />
                </Field>
              </>
            )}

            {authMode === "oauth_authorization_code" && (
              <>
                <Field label="MCP Server URL" hint="used for OAuth discovery">
                  <input value={authFields.mcp_url}
                    onChange={e => setAuthFields({ ...authFields, mcp_url: e.target.value })}
                    placeholder="http://localhost:9090/mcp" className={inputCls} />
                </Field>
                <Field label="Redirect URI" hint="OAuth callback URL">
                  <input value={authFields.redirect_uri}
                    onChange={e => setAuthFields({ ...authFields, redirect_uri: e.target.value })}
                    placeholder="http://localhost:8080/oauth/callback" className={inputCls} />
                </Field>
                <label className="flex items-center gap-2.5 text-sm text-slate-700">
                  <input type="checkbox" checked={authFields.refresh_on_start}
                    onChange={e => setAuthFields({ ...authFields, refresh_on_start: e.target.checked })}
                    className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500/20" />
                  Refresh token on gateway startup
                </label>
              </>
            )}
          </Section>
        )}

        {/* Environment Variables */}
        <Section
          title="Environment Variables"
          subtitle="Secrets and config injected into the server process"
          action={
            <button type="button" onClick={addEnvRow}
              className="flex items-center gap-1.5 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 transition hover:bg-slate-50 hover:text-slate-800">
              <Plus className="h-3 w-3" /> Add
            </button>
          }
        >
          {envRows.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 py-6 text-center">
              <p className="text-sm text-slate-400">No environment variables</p>
              <p className="mt-0.5 text-[11px] text-slate-400">
                Click "Add" to inject env vars like <code className="rounded bg-slate-100 px-1 font-mono text-slate-600">NOTION_TOKEN</code>
              </p>
            </div>
          ) : (
            <div className="space-y-2">
              <div className="grid grid-cols-[1fr_1fr_68px] gap-2 px-1">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Key</span>
                <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Value</span>
                <span />
              </div>
              {envRows.map(row => (
                <div key={row.id} className="grid grid-cols-[1fr_1fr_68px] items-center gap-2">
                  <input value={row.key} onChange={e => updateEnvRow(row.id, "key", e.target.value)}
                    placeholder="NOTION_TOKEN"
                    className="rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono text-xs text-slate-800 placeholder-slate-400 focus:border-blue-400 focus:outline-none" />
                  <div className="relative">
                    <input type={hiddenValues.has(row.id) ? "password" : "text"}
                      value={row.value} onChange={e => updateEnvRow(row.id, "value", e.target.value)}
                      placeholder="your-secret-value"
                      className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-3 pr-8 font-mono text-xs text-slate-800 placeholder-slate-400 focus:border-blue-400 focus:outline-none" />
                    <button type="button" onClick={() => toggleHide(row.id)}
                      className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600">
                      {hiddenValues.has(row.id)
                        ? <EyeOff className="h-3.5 w-3.5" />
                        : <Eye className="h-3.5 w-3.5" />}
                    </button>
                  </div>
                  <button type="button" onClick={() => removeEnvRow(row.id)}
                    className="flex h-[34px] w-[34px] items-center justify-center rounded-md text-slate-300 transition hover:bg-red-50 hover:text-red-500">
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </Section>

        {/* Metadata */}
        <Section title="Metadata">
          <Field label="Owner">
            <input value={form.owner ?? ""} onChange={e => setForm({ ...form, owner: e.target.value })} className={inputCls} />
          </Field>
          <Field label="Description">
            <textarea value={form.description ?? ""} onChange={e => setForm({ ...form, description: e.target.value })}
              rows={2} placeholder="Brief description of this server..."
              className={`${inputCls} resize-none`} />
          </Field>
        </Section>

        {/* Actions */}
        <div className="flex justify-end gap-3 pt-2">
          <Link to="/app/servers"
            className="rounded-lg border border-slate-200 px-5 py-2 text-sm font-medium text-slate-600 transition hover:bg-slate-50">
            Cancel
          </Link>
          <button type="submit" disabled={createServer.isPending}
            className="rounded-lg bg-slate-900 px-6 py-2 text-sm font-medium text-white transition hover:bg-slate-800 disabled:opacity-50">
            {createServer.isPending ? "Creating..." : "Create Server"}
          </button>
        </div>
      </form>
    </div>
  );
}

/* ── Sub-components ── */

function Section({ title, subtitle, action, children }: {
  title: string; subtitle?: string; action?: React.ReactNode; children: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-slate-200/60 bg-white shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
        <div>
          <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
          {subtitle && <p className="mt-0.5 text-[11px] text-slate-500">{subtitle}</p>}
        </div>
        {action}
      </div>
      <div className="space-y-4 p-5">{children}</div>
    </div>
  );
}

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div>
      <label className={labelCls}>
        {label}
        {hint && <span className="ml-1.5 font-normal text-slate-400">({hint})</span>}
      </label>
      {children}
    </div>
  );
}
