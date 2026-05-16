import { useState, createContext, useContext, useCallback, type ReactNode } from "react";
import { X, CheckCircle2, AlertCircle } from "lucide-react";

interface Toast { id: number; type: "success" | "error"; message: string; }
const ToastContext = createContext<{ toast: (t: "success"|"error", m: string) => void }>({ toast: () => {} });
export const useToast = () => useContext(ToastContext);
let nextId = 0;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const toast = useCallback((type: "success"|"error", message: string) => {
    const id = nextId++;
    setToasts(p => [...p, { id, type, message }]);
    setTimeout(() => setToasts(p => p.filter(t => t.id !== id)), 4000);
  }, []);
  const dismiss = useCallback((id: number) => setToasts(p => p.filter(t => t.id !== id)), []);

  return (
    <ToastContext.Provider value={{ toast }}>
      {children}
      <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2">
        {toasts.map(t => (
          <div key={t.id} className={`flex max-w-sm items-start gap-3 rounded-xl border px-4 py-3 shadow-lg ${
            t.type === "success"
              ? "border-emerald-200 bg-white text-emerald-700"
              : "border-red-200    bg-white text-red-700"
          }`}>
            {t.type === "success"
              ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
              : <AlertCircle  className="mt-0.5 h-4 w-4 shrink-0 text-red-500" />}
            <span className="flex-1 text-sm text-slate-700">{t.message}</span>
            <button onClick={() => dismiss(t.id)} className="text-slate-400 hover:text-slate-600"><X className="h-3.5 w-3.5" /></button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
