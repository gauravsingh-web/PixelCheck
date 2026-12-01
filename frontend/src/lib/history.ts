import type { DetectResponse, HistoryEntry } from "./types";

const STORAGE_KEY = "pixelcheck_history_v1";
const MAX_HISTORY_ITEMS = 30;

export function loadHistory(): HistoryEntry[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (item): item is HistoryEntry =>
        Boolean(item && typeof item.id === "string" && item.result && typeof item.result.verdict === "string")
    );
  } catch {
    return [];
  }
}

function persistHistory(entries: HistoryEntry[]): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(entries.slice(0, MAX_HISTORY_ITEMS)));
  } catch {
    // If localStorage is full, prune older entries and retry once
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(entries.slice(0, 10)));
    } catch {
      // Ignore storage quota errors silently
    }
  }
}

export function saveHistoryEntry(entry: HistoryEntry): HistoryEntry[] {
  const existing = loadHistory().filter((item) => item.id !== entry.id);
  const updated = [entry, ...existing].slice(0, MAX_HISTORY_ITEMS);
  persistHistory(updated);
  return updated;
}

export function getHistoryEntry(id: string): HistoryEntry | null {
  return loadHistory().find((item) => item.id === id) ?? null;
}

export function deleteHistoryEntry(id: string): HistoryEntry[] {
  const updated = loadHistory().filter((item) => item.id !== id);
  persistHistory(updated);
  return updated;
}

export function clearHistory(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Ignore
  }
}

export async function createThumbnailDataUrl(file: File, maxDimension = 360): Promise<string> {
  const objectUrl = URL.createObjectURL(file);
  try {
    const dataUrl = await new Promise<string>((resolve) => {
      const img = new Image();
      img.onload = () => {
        const scale = Math.min(1, maxDimension / Math.max(img.naturalWidth, img.naturalHeight));
        const width = Math.max(1, Math.round(img.naturalWidth * scale));
        const height = Math.max(1, Math.round(img.naturalHeight * scale));
        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext("2d");
        if (!ctx) {
          resolve("");
          return;
        }
        ctx.fillStyle = "#FFFFFF";
        ctx.fillRect(0, 0, width, height);
        ctx.drawImage(img, 0, 0, width, height);
        resolve(canvas.toDataURL("image/jpeg", 0.78));
      };
      img.onerror = () => resolve("");
      img.src = objectUrl;
    });
    return dataUrl;
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
}

export interface SharedReportPayload {
  fileName: string;
  createdAt: string;
  result: DetectResponse;
}

export function encodeSharedReport(payload: SharedReportPayload): string {
  try {
    const json = JSON.stringify(payload);
    const bytes = new TextEncoder().encode(json);
    let binary = "";
    for (let i = 0; i < bytes.length; i += 1) {
      binary += String.fromCharCode(bytes[i]);
    }
    return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  } catch {
    return "";
  }
}

export function decodeSharedReport(encoded: string): SharedReportPayload | null {
  try {
    const padded = encoded.replace(/-/g, "+").replace(/_/g, "/") + "==".slice(0, (4 - (encoded.length % 4)) % 4);
    const binary = atob(padded);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i += 1) {
      bytes[i] = binary.charCodeAt(i);
    }
    const parsed = JSON.parse(new TextDecoder().decode(bytes)) as SharedReportPayload;
    if (
      parsed &&
      typeof parsed.fileName === "string" &&
      parsed.result &&
      typeof parsed.result.verdict === "string" &&
      typeof parsed.result.confidence === "number"
    ) {
      return parsed;
    }
    return null;
  } catch {
    return null;
  }
}
