import { createBrowserRouter } from "react-router-dom";
import { AppShell } from "@/components/layout/app-shell";
import { DashboardPage } from "@/pages/dashboard";
import { ServersPage } from "@/pages/servers/index";
import { ServerDetailPage } from "@/pages/servers/server-detail";
import { ServerFormPage } from "@/pages/servers/server-form";
import { PolicyPage } from "@/pages/policy/index";
import { BomPage } from "@/pages/bom/index";
import { BomHistoryPage } from "@/pages/bom/bom-history";
import { AuditPage } from "@/pages/audit/index";
import { ConfigPage } from "@/pages/config/index";
import { AuthPage } from "@/pages/auth/index";

export const router = createBrowserRouter([
  {
    path: "/app",
    element: <AppShell />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: "servers", element: <ServersPage /> },
      { path: "servers/new", element: <ServerFormPage /> },
      { path: "servers/:serverId", element: <ServerDetailPage /> },
      { path: "policy", element: <PolicyPage /> },
      { path: "bom", element: <BomPage /> },
      { path: "bom/history", element: <BomHistoryPage /> },
      { path: "audit", element: <AuditPage /> },
      { path: "config", element: <ConfigPage /> },
      { path: "auth", element: <AuthPage /> },
    ],
  },
]);
