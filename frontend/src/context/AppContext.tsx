"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { CheckCircle2, AlertCircle, X } from "lucide-react";

export interface PendingUpload {
  file: File;
  previewUrl: string;
  width: number;
  height: number;
}

interface ToastMessage {
  id: number;
  message: string;
  tone: "info" | "error";
}

interface AppContextValue {
  pendingUpload: PendingUpload | null;
  setPendingUpload: (upload: PendingUpload | null) => void;
  clearPendingUpload: () => void;
  showToast: (message: string, tone?: "info" | "error") => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [pendingUpload, setPendingUploadState] = useState<PendingUpload | null>(null);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const pendingRef = React.useRef<PendingUpload | null>(null);

  const setPendingUpload = useCallback((next: PendingUpload | null) => {
    if (pendingRef.current && pendingRef.current.previewUrl !== next?.previewUrl) {
      URL.revokeObjectURL(pendingRef.current.previewUrl);
    }
    pendingRef.current = next;
    setPendingUploadState(next);
  }, []);

  const clearPendingUpload = useCallback(() => {
    if (pendingRef.current) {
      URL.revokeObjectURL(pendingRef.current.previewUrl);
      pendingRef.current = null;
    }
    setPendingUploadState(null);
  }, []);

  useEffect(() => {
    return () => {
      if (pendingRef.current) {
        URL.revokeObjectURL(pendingRef.current.previewUrl);
        pendingRef.current = null;
      }
    };
  }, []);

  const showToast = useCallback((message: string, tone: "info" | "error" = "info") => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev.slice(-2), { id, message, tone }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  const dismissToast = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  return (
    <AppContext.Provider value={{ pendingUpload, setPendingUpload, clearPendingUpload, showToast }}>
      {children}
      <div
        aria-live="polite"
        className="no-print pointer-events-none fixed bottom-5 right-5 z-50 flex w-full max-w-sm flex-col gap-2 px-4 sm:px-0"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role="status"
            className={`pointer-events-auto flex items-start gap-3 rounded-lg border bg-white px-4 py-3 text-sm shadow-card ${
              toast.tone === "error"
                ? "border-[#E7C2B0] text-[#9A3412]"
                : "border-[#E4DFD5] text-[#1F1F1F]"
            }`}
          >
            {toast.tone === "error" ? (
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#9A3412]" aria-hidden="true" />
            ) : (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#0F766E]" aria-hidden="true" />
            )}
            <span className="flex-1 leading-snug">{toast.message}</span>
            <button
              type="button"
              onClick={() => dismissToast(toast.id)}
              aria-label="Dismiss notification"
              className="rounded p-0.5 text-[#57534E] hover:bg-[#F3EFE8] hover:text-[#1F1F1F]"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        ))}
      </div>
    </AppContext.Provider>
  );
}

export function useAppContext(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useAppContext must be used within AppProvider");
  }
  return ctx;
}
