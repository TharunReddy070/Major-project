import { NavLink } from "react-router-dom";
import {
  LayoutDashboard, Server, Shield, FileJson2,
  ScrollText, Settings, KeyRound, ShieldCheck,
} from "lucide-react";
import { cn } from "@/lib/utils";

const links = [
  { to: "/app",         icon: LayoutDashboard, label: "Dashboard", end: true },
  { to: "/app/servers", icon: Server,          label: "Servers" },
  { to: "/app/policy",  icon: Shield,          label: "Policy" },
  { to: "/app/bom",     icon: FileJson2,       label: "BOM" },
  { to: "/app/audit",   icon: ScrollText,      label: "Audit" },
  { to: "/app/config",  icon: Settings,        label: "Config" },
  { to: "/app/auth",    icon: KeyRound,        label: "Auth" },
];

export function Sidebar({ collapsed }: { collapsed: boolean }) {
  return (
    <aside className={cn(
      "fixed left-0 top-0 z-30 flex h-screen flex-col bg-slate-900 transition-all duration-200",
      collapsed ? "w-[60px]" : "w-[240px]"
    )}>
      {/* Logo */}
      <div className={cn(
        "flex h-16 items-center gap-3 border-b border-white/[0.06]",
        collapsed ? "justify-center" : "px-5"
      )}>
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blue-600">
          <ShieldCheck className="h-4 w-4 text-white" />
        </div>
        {!collapsed && (
          <div className="flex items-baseline gap-2">
            <span className="text-[15px] font-bold tracking-tight text-white">Armor1</span>
            <span className="rounded bg-white/[0.08] px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-[0.12em] text-blue-400">
              MCP
            </span>
          </div>
        )}
      </div>

      {/* Nav */}
      <nav className="flex-1 space-y-0.5 px-3 py-5">
        {links.map((link) => (
          <NavLink
            key={link.to}
            to={link.to}
            end={link.end}
            className={({ isActive }) =>
              cn(
                "group flex items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium transition-all duration-150",
                collapsed && "justify-center px-0",
                isActive
                  ? "bg-white/[0.1] text-white"
                  : "text-slate-400 hover:bg-white/[0.05] hover:text-slate-200"
              )
            }
          >
            {({ isActive }) => (
              <>
                <link.icon className={cn(
                  "h-[18px] w-[18px] shrink-0 transition-colors",
                  isActive ? "text-blue-400" : "text-slate-500 group-hover:text-slate-300"
                )} />
                {!collapsed && <span>{link.label}</span>}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      {/* Footer */}
      <div className="border-t border-white/[0.06] px-4 py-4">
        {collapsed ? (
          <div className="mx-auto h-2 w-2 rounded-full bg-emerald-400" />
        ) : (
          <div className="flex items-center gap-2.5">
            <div className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            <span className="text-[11px] font-medium text-slate-500">mcp-pro v0.1.0</span>
          </div>
        )}
      </div>
    </aside>
  );
}
