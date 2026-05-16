export function JsonViewer({ data, maxHeight = "400px" }: { data: unknown; maxHeight?: string }) {
  return (
    <pre
      className="overflow-auto rounded-lg border border-slate-100 bg-slate-50 p-3 font-mono text-xs leading-relaxed text-slate-600"
      style={{ maxHeight }}
    >
      {JSON.stringify(data, null, 2)}
    </pre>
  );
}
