"use client";

import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  Link2,
  Printer,
  RotateCcw,
  ShieldCheck,
} from "lucide-react";
import { useAppContext } from "@/context/AppContext";
import { BRAND } from "@/lib/brand";
import type { DetectResponse } from "@/lib/types";
import {
  formatBytes,
  formatDateTime,
  formatProviderName,
  getVerdictPresentation,
} from "@/lib/verdict";
import { ConfidenceMeter } from "./ConfidenceMeter";
import { ReasonItemCard } from "./ReasonItemCard";

interface ResultViewProps {
  fileName: string;
  previewUrl: string | null;
  createdAt: string;
  result: DetectResponse;
  shareUrl: string;
  onCheckAnother: () => void;
}

export function ResultView({
  fileName,
  previewUrl,
  createdAt,
  result,
  shareUrl,
  onCheckAnother,
}: ResultViewProps) {
  const { showToast } = useAppContext();
  const presentation = getVerdictPresentation(result.verdict, result.confidence);

  const VerdictIcon =
    result.verdict === "real"
      ? CheckCircle2
      : result.verdict === "ai_generated"
        ? AlertTriangle
        : HelpCircle;

  const handleCopyLink = async () => {
    try {
      await navigator.clipboard.writeText(shareUrl);
      showToast("Result link copied to clipboard.");
    } catch {
      showToast("Could not copy automatically. You can copy the address bar URL.", "error");
    }
  };

  const handlePrintReport = () => {
    window.print();
  };

  return (
    <div className="space-y-6">
      {/* Print-only masthead */}
      <div className="hidden border-b border-[#D2CBC0] pb-4 print-only">
        <p className="font-serif text-xl font-semibold text-[#1F1F1F]">
          {BRAND.name} · Image Screening Report
        </p>
        <p className="mt-1 text-xs text-[#57534E]">
          File: {fileName} · Checked: {formatDateTime(createdAt)}
        </p>
      </div>

      {/* Verdict Banner */}
      <section
        aria-label="Detection verdict"
        className={`print-card rounded-lg border p-5 shadow-card sm:p-7 ${presentation.panelClasses}`}
      >
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-2.5">
            <span
              className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-semibold ${presentation.badgeClasses}`}
            >
              <VerdictIcon className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Screening verdict</span>
            </span>

            <h1 className="font-serif text-3xl font-semibold tracking-tight text-[#1F1F1F] sm:text-4xl">
              {presentation.label}
            </h1>

            <p className="max-w-2xl text-sm leading-relaxed text-[#57534E] sm:text-base">
              {presentation.shortNote}
            </p>
          </div>

          <div className="no-print flex shrink-0 flex-wrap gap-2.5">
            <button
              type="button"
              onClick={onCheckAnother}
              className="inline-flex items-center gap-2 rounded-lg bg-[#0F766E] px-4 py-2.5 text-sm font-medium text-white shadow-card transition-colors hover:bg-[#0D645D]"
            >
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
              <span>Check another image</span>
            </button>
          </div>
        </div>

        <div className="no-print mt-5 flex flex-wrap items-center gap-2.5 border-t border-[#E4DFD5]/80 pt-4">
          <button
            type="button"
            onClick={handlePrintReport}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#D2CBC0] bg-white px-3.5 py-2 text-xs font-medium text-[#1F1F1F] transition-colors hover:bg-[#FAF8F5]"
          >
            <Printer className="h-3.5 w-3.5 text-[#57534E]" aria-hidden="true" />
            <span>Download report (PDF / Print)</span>
          </button>

          <button
            type="button"
            onClick={() => void handleCopyLink()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#D2CBC0] bg-white px-3.5 py-2 text-xs font-medium text-[#1F1F1F] transition-colors hover:bg-[#FAF8F5]"
          >
            <Link2 className="h-3.5 w-3.5 text-[#57534E]" aria-hidden="true" />
            <span>Copy result link</span>
          </button>

          <span className="ml-auto text-xs text-[#57534E]">
            Checked {formatDateTime(createdAt)}
          </span>
        </div>
      </section>

      <ConfidenceMeter confidence={result.confidence} verdict={result.verdict} />

      {result.realityDefender && (
        <div
          aria-label="Reality Defender verification"
          className="print-card flex flex-col gap-2 rounded-lg border border-[#E4DFD5] bg-white px-4 py-3 shadow-card sm:flex-row sm:items-center sm:justify-between"
        >
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="h-4 w-4 shrink-0 text-[#0F766E]" aria-hidden="true" />
            <span className="text-sm font-medium text-[#1F1F1F]">
              Verified by Reality Defender
            </span>
            <span className="rounded border border-[#E4DFD5] bg-[#FAF8F5] px-2 py-0.5 text-[11px] font-medium text-[#57534E]">
              {result.realityDefender.status}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs text-[#57534E]">
            <span className="font-semibold tabular-nums text-[#1F1F1F]">
              {result.realityDefender.aiProbability}% AI probability
            </span>
            {result.realityDefender.models.length > 0 && (
              <span className="text-[#78716C]">
                ({result.realityDefender.models.length} model
                {result.realityDefender.models.length === 1 ? "" : "s"} checked)
              </span>
            )}
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left column: Image + technical details */}
        <div className="space-y-5 lg:col-span-5">
          <div className="print-card overflow-hidden rounded-lg border border-[#E4DFD5] bg-white shadow-card">
            {previewUrl ? (
              <div className="bg-[#F3EFE8] p-3">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={previewUrl}
                  alt={`Inspected image: ${fileName}`}
                  className="mx-auto max-h-80 w-full rounded object-contain"
                />
              </div>
            ) : (
              <div className="bg-[#FAF8F5] px-5 py-10 text-center">
                <p className="text-sm font-medium text-[#1F1F1F]">Image preview unavailable</p>
                <p className="mt-1 text-xs leading-relaxed text-[#57534E]">
                  {BRAND.name} never stores uploaded images on a server, so shared links include the report without the original photo.
                </p>
              </div>
            )}
            <div className="border-t border-[#E4DFD5] px-4 py-3">
              <p className="truncate text-sm font-medium text-[#1F1F1F]">{fileName}</p>
            </div>
          </div>

          <section
            aria-label="Image details"
            className="print-card rounded-lg border border-[#E4DFD5] bg-white p-5 shadow-card"
          >
            <h2 className="font-serif text-lg font-semibold text-[#1F1F1F]">Image details</h2>
            <dl className="mt-3 divide-y divide-[#E4DFD5] text-sm">
              <div className="flex items-center justify-between py-2">
                <dt className="text-[#57534E]">Format</dt>
                <dd className="font-medium text-[#1F1F1F]">{result.metadata.format}</dd>
              </div>
              <div className="flex items-center justify-between py-2">
                <dt className="text-[#57534E]">Dimensions</dt>
                <dd className="font-medium tabular-nums text-[#1F1F1F]">
                  {result.metadata.width} × {result.metadata.height} px
                </dd>
              </div>
              <div className="flex items-center justify-between py-2">
                <dt className="text-[#57534E]">File size</dt>
                <dd className="font-medium tabular-nums text-[#1F1F1F]">
                  {formatBytes(result.metadata.sizeBytes)}
                </dd>
              </div>
              <div className="flex items-center justify-between py-2">
                <dt className="text-[#57534E]">EXIF camera data</dt>
                <dd className="font-medium text-[#1F1F1F]">
                  {result.metadata.hasExif ? "Present" : "Not present"}
                </dd>
              </div>
              <div className="pt-2.5">
                <dt className="text-xs font-medium uppercase tracking-wide text-[#57534E]">
                  Metadata notes
                </dt>
                <dd className="mt-1 text-xs leading-relaxed text-[#57534E]">
                  {result.metadata.exifSummary}
                </dd>
              </div>
            </dl>
          </section>

          <section
            aria-label="Checks run"
            className="print-card rounded-lg border border-[#E4DFD5] bg-white p-5 shadow-card"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-serif text-lg font-semibold text-[#1F1F1F]">Checks run</h2>
              <span className="text-xs tabular-nums text-[#57534E]">
                {result.processingMs} ms
              </span>
            </div>
            <ul className="mt-3 space-y-2 text-sm">
              {result.providers.map((provider) => (
                <li
                  key={provider.name}
                  className="flex items-center justify-between rounded-md border border-[#E4DFD5] bg-[#FAF8F5] px-3 py-2"
                >
                  <span className="font-medium text-[#1F1F1F]">
                    {formatProviderName(provider.name)}
                  </span>
                  {provider.status === "ok" ? (
                    <span className="text-xs font-medium tabular-nums text-[#0F766E]">
                      {Math.round(provider.score * 100)}% synthetic signal
                    </span>
                  ) : (
                    <span className="text-xs text-[#92400E]">Unavailable</span>
                  )}
                </li>
              ))}
            </ul>
          </section>
        </div>

        {/* Right column: Reasons & Honest Disclaimer */}
        <div className="space-y-5 lg:col-span-7">
          <section aria-label="Reasons for verdict" className="space-y-3">
            <div>
              <h2 className="font-serif text-xl font-semibold text-[#1F1F1F]">
                Why we think this
              </h2>
              <p className="mt-1 text-sm text-[#57534E]">
                Key visual and technical signals noticed during screening. Select the info button on any item for context.
              </p>
            </div>

            <ul className="space-y-3">
              {result.reasons.map((reason) => (
                <ReasonItemCard key={reason.title} reason={reason} />
              ))}
            </ul>
          </section>

          <aside
            aria-label="Accuracy disclaimer"
            className="print-card rounded-lg border border-[#E4DFD5] bg-[#F3EFE8] p-4 sm:p-5"
          >
            <p className="text-sm font-semibold text-[#1F1F1F]">
              Results are probabilities, not proof
            </p>
            <p className="mt-1 text-sm leading-relaxed text-[#57534E]">
              No image detector is 100% accurate. Screenshots, messaging-app compression, heavy color grading, and newly released generators can all skew scores. Use this alongside source checking and human judgment.
            </p>
          </aside>
        </div>
      </div>
    </div>
  );
}
