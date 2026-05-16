import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "@/lib/api-client";
import { Loading, EmptyState } from "@/components/shared/loading";
import { truncateHash, formatDate } from "@/lib/utils";
import { ArrowLeft } from "lucide-react";
import type { BomSnapshotSummary } from "@/types";

export function BomHistoryPage() {
  const { data: snapshots, isLoading } = useQuery({
    queryKey: ["bom-history"],
    queryFn: () => api.get<BomSnapshotSummary[]>("/api/v1/bom/history?limit=50"),
  });

  if (isLoading) return <Loading />;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Link to="/app/bom" className="rounded-md p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600">
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">BOM History</h1>
          <p className="mt-1 text-sm text-slate-500">All generated snapshots</p>
        </div>
      </div>

      {!snapshots?.length ? (
        <EmptyState title="No snapshots yet" description="Generate a BOM to start tracking history" />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200/60 bg-white shadow-[0_1px_3px_rgba(0,0,0,0.04)]">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50/60">
                <th className="px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">ID</th>
                <th className="px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Hash</th>
                <th className="px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Created</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-50">
              {snapshots.map((snap) => (
                <tr key={snap.id} className="table-row-hover">
                  <td className="px-5 py-3 text-sm font-medium text-slate-500">#{snap.id}</td>
                  <td className="px-5 py-3 font-mono text-sm font-semibold text-blue-600">{truncateHash(snap.canonical_hash)}</td>
                  <td className="px-5 py-3 text-xs text-slate-500">{formatDate(snap.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
