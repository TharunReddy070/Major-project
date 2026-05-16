import { useState } from "react";
import { Outlet } from "react-router-dom";
import { Sidebar } from "./sidebar";
import { Header } from "./header";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import { cn } from "@/lib/utils";

export function AppShell() {
  const [collapsed, setCollapsed] = useState(false);
  const healthQuery = useQuery({
    queryKey: ["gateway-health"],
    queryFn: () => api.get<Record<string, unknown>>("/api/v1/gateway/health"),
    refetchInterval: 10_000,
    retry: false,
  });

  return (
    <div className="min-h-screen bg-[#f8fafc]">
      <Sidebar collapsed={collapsed} />
      <div className={cn(
        "flex min-h-screen flex-col transition-all duration-200",
        collapsed ? "ml-[60px]" : "ml-[240px]"
      )}>
        <Header onToggleSidebar={() => setCollapsed(!collapsed)} connected={healthQuery.isSuccess} />
        <main className="flex-1 px-8 py-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
