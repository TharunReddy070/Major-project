import { useState } from "react";
import { Menu, Circle, Key } from "lucide-react";
import { getToken, setToken } from "@/lib/api-client";
import { useQueryClient } from "@tanstack/react-query";

export function Header({ onToggleSidebar, connected }: { onToggleSidebar: () => void; connected: boolean }) {
  const [tokenInput, setTokenInput] = useState(getToken());
  const qc = useQueryClient();

  function save() { setToken(tokenInput); qc.invalidateQueries(); }
  function dev()  { setTokenInput("dev-token"); setToken("dev-token"); qc.invalidateQueries(); }

  return (
    <header className="sticky top-0 z-20 flex h-14 items-center gap-4 border-b border-slate-200/80 bg-white/80 px-5 backdrop-blur-md">
      <button onClick={onToggleSidebar}
        className="rounded-md p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600">
        <Menu className="h-4 w-4" />
      </button>

      <div className="mr-auto flex items-center gap-2">
        <span className="text-sm font-semibold text-slate-800">MCP Gateway</span>
      </div>

      {/* Connection status */}
      <div className="flex items-center gap-1.5 text-xs font-medium">
        <Circle className={`h-2 w-2 fill-current ${connected ? "text-emerald-500" : "text-red-400"}`} />
        <span className={connected ? "text-slate-600" : "text-red-500"}>
          {connected ? "Connected" : "Disconnected"}
        </span>
      </div>

      <div className="h-4 w-px bg-slate-200" />

      {/* Token input */}
      <div className="flex items-center gap-1.5">
        <div className="relative">
          <Key className="absolute left-2.5 top-1/2 h-3 w-3 -translate-y-1/2 text-slate-400" />
          <input
            type="password"
            placeholder="Bearer token"
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && save()}
            className="h-8 w-40 rounded-md border border-slate-200 bg-slate-50 pl-7 pr-2 text-xs text-slate-700 placeholder-slate-400 transition focus:border-blue-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/10"
          />
        </div>
        <button onClick={save}
          className="h-8 rounded-md bg-slate-900 px-3 text-xs font-medium text-white transition hover:bg-slate-800">
          Save
        </button>
        <button onClick={dev}
          className="h-8 rounded-md border border-slate-200 px-2 text-xs font-medium text-slate-500 transition hover:bg-slate-50 hover:text-slate-700">
          Dev
        </button>
      </div>
    </header>
  );
}
