"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, ImageOff, Trash2 } from "lucide-react";
import { HistoryGridSkeleton } from "@/components/SkeletonLoader";
import { useAppContext } from "@/context/AppContext";
import { clearHistory, deleteHistoryEntry, loadHistory } from "@/lib/history";
import type { HistoryEntry } from "@/lib/types";
import { formatDateTime, getVerdictPresentation } from "@/lib/verdict";

export default function HistoryPage() {
  const { showToast } = useAppContext();
  const [hydrated, setHydrated] = useState(false);
  const [entries, setEntries] = useState<HistoryEntry[]>([]);
  const [confirmClear, setConfirmClear] = useState(false);

  useEffect(() => {
    setEntries(loadHistory());
    setHydrated(true);
  }, []);

  const handleDelete = (id: string, fileName: string) => {
    const updated = deleteHistoryEntry(id);
    setEntries(updated);
    showToast(`Removed "${fileName}" from history.`);
  };

  const handleClearAll = () => {
    clearHistory();
    setEntries([]);
    setConfirmClear(false);
    showToast("Cleared all saved checks from this browser.");
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 border-b border-[#E4DFD5] pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-serif text-3xl font-semibold text-[#1F1F1F] sm:text-4xl">
            Check history
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-[#57534E] sm:text-base">
            Previous image checks stored locally in this browser. Clearing your browser storage or clicking &ldquo;Clear all&rdquo; removes them permanently.
          </p>
        </div>

        {hydrated && entries.length > 0 && (
          <div className="flex items-center gap-2">
            {confirmClear ? (
              <>
                <button
                  type="button"
                  onClick={handleClearAll}
                  className="rounded-lg bg-[#9A3412] px-3.5 py-2 text-xs font-medium text-white transition-colors hover:bg-[#7C2D12]"
                >
                  Confirm clear all
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmClear(false)}
                  className="rounded-lg border border-[#D2CBC0] bg-white px-3.5 py-2 text-xs font-medium text-[#1F1F1F] hover:bg-[#FAF8F5]"
                >
                  Cancel
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={() => setConfirmClear(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#D2CBC0] bg-white px-3.5 py-2 text-xs font-medium text-[#1F1F1F] transition-colors hover:border-[#9A3412] hover:text-[#9A3412]"
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Clear all</span>
              </button>
            )}
          </div>
        )}
      </div>

      {!hydrated ? (
        <HistoryGridSkeleton />
      ) : entries.length === 0 ? (
        <div className="rounded-lg border border-[#E4DFD5] bg-white p-8 text-center shadow-card sm:p-12">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-lg border border-[#E4DFD5] bg-[#FAF8F5] text-[#57534E]">
            <ImageOff className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="mt-4 font-serif text-xl font-semibold text-[#1F1F1F]">
            No checks saved yet
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-[#57534E]">
            When you inspect an image, a small thumbnail and summary report are saved here in your browser for quick reference.
          </p>
          <div className="mt-6">
            <Link
              href="/"
              className="inline-flex items-center gap-2 rounded-lg bg-[#0F766E] px-5 py-2.5 text-sm font-medium text-white shadow-card transition-colors hover:bg-[#0D645D]"
            >
              <span>Check an image</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </div>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {entries.map((entry) => {
            const presentation = getVerdictPresentation(
              entry.result.verdict,
              entry.result.confidence
            );
            return (
              <article
                key={entry.id}
                className="flex flex-col overflow-hidden rounded-lg border border-[#E4DFD5] bg-white shadow-card transition-colors hover:border-[#D2CBC0]"
              >
                <Link
                  href={`/analyze?id=${encodeURIComponent(entry.id)}`}
                  className="group block focus-visible:outline-offset-[-2px]"
                >
                  <div className="h-44 w-full overflow-hidden border-b border-[#E4DFD5] bg-[#F3EFE8]">
                    {entry.thumbnailDataUrl ? (
                      /* eslint-disable-next-line @next/next/no-img-element */
                      <img
                        src={entry.thumbnailDataUrl}
                        alt={`Thumbnail of ${entry.fileName}`}
                        className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.02]"
                      />
                    ) : (
                      <div className="flex h-full w-full items-center justify-center text-xs text-[#57534E]">
                        No preview saved
                      </div>
                    )}
                  </div>
                </Link>

                <div className="flex flex-1 flex-col justify-between p-4">
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`inline-flex rounded-md border px-2 py-0.5 text-xs font-semibold ${presentation.badgeClasses}`}
                      >
                        {presentation.label}
                      </span>
                      <span className="text-xs font-medium tabular-nums text-[#57534E]">
                        {entry.result.confidence}/100
                      </span>
                    </div>

                    <Link
                      href={`/analyze?id=${encodeURIComponent(entry.id)}`}
                      className="block truncate text-sm font-semibold text-[#1F1F1F] hover:text-[#0F766E]"
                    >
                      {entry.fileName}
                    </Link>

                    <p className="text-xs text-[#57534E]">
                      {formatDateTime(entry.createdAt)}
                    </p>
                  </div>

                  <div className="mt-4 flex items-center justify-between border-t border-[#E4DFD5] pt-3">
                    <Link
                      href={`/analyze?id=${encodeURIComponent(entry.id)}`}
                      className="text-xs font-medium text-[#0F766E] hover:underline"
                    >
                      Open report
                    </Link>

                    <button
                      type="button"
                      onClick={() => handleDelete(entry.id, entry.fileName)}
                      aria-label={`Delete check for ${entry.fileName}`}
                      className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-[#57534E] transition-colors hover:bg-[#FDF2EC] hover:text-[#9A3412]"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Delete</span>
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
