import React from "react";
import type { Verdict } from "@/lib/types";
import { getVerdictPresentation } from "@/lib/verdict";

interface ConfidenceMeterProps {
  confidence: number;
  verdict: Verdict;
}

export function ConfidenceMeter({ confidence, verdict }: ConfidenceMeterProps) {
  const clamped = Math.max(0, Math.min(100, Math.round(confidence)));
  const presentation = getVerdictPresentation(verdict, clamped);

  return (
    <div className="rounded-lg border border-[#E4DFD5] bg-white p-4 sm:p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="text-sm font-medium text-[#1F1F1F]">
          Synthetic signal score
        </span>
        <span className="text-sm font-semibold tabular-nums text-[#1F1F1F]">
          {clamped} / 100
        </span>
      </div>

      <div className="relative mt-3 h-3.5 w-full overflow-hidden rounded-md border border-[#E4DFD5] bg-[#F3EFE8]">
        {/* Highlight the 40-60% uncertainty zone */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 left-[40%] z-0 w-[20%] bg-[#FAF3E1]"
        />
        <div
          role="progressbar"
          aria-valuenow={clamped}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`Synthetic signal score: ${clamped} out of 100`}
          className={`relative z-10 h-full transition-all duration-500 ${presentation.barColor}`}
          style={{ width: `${Math.max(2, clamped)}%` }}
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 left-[40%] z-20 w-[20%] border-x border-dashed border-[#A69573]"
        />
      </div>

      <div className="mt-2 flex items-center justify-between text-xs text-[#57534E]">
        <span>0 · Likely real</span>
        <span className="text-[#92400E]">40–60 · Not sure</span>
        <span>100 · Likely AI</span>
      </div>
    </div>
  );
}
