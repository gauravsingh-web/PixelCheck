import React from "react";

export function AnalyzeSkeleton() {
  return (
    <div className="grid gap-8 lg:grid-cols-12" aria-hidden="true">
      <div className="lg:col-span-5">
        <div className="h-72 w-full animate-pulse rounded-lg border border-[#E4DFD5] bg-[#EBE6DD]" />
        <div className="mt-4 h-32 w-full animate-pulse rounded-lg border border-[#E4DFD5] bg-[#F3EFE8]" />
      </div>
      <div className="space-y-4 lg:col-span-7">
        <div className="h-32 w-full animate-pulse rounded-lg border border-[#E4DFD5] bg-[#F3EFE8]" />
        <div className="h-20 w-full animate-pulse rounded-lg border border-[#E4DFD5] bg-[#F3EFE8]" />
        <div className="h-20 w-full animate-pulse rounded-lg border border-[#E4DFD5] bg-[#F3EFE8]" />
        <div className="h-20 w-full animate-pulse rounded-lg border border-[#E4DFD5] bg-[#F3EFE8]" />
      </div>
    </div>
  );
}

export function HistoryGridSkeleton() {
  return (
    <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3" aria-hidden="true">
      {[1, 2, 3].map((item) => (
        <div key={item} className="overflow-hidden rounded-lg border border-[#E4DFD5] bg-white p-3 shadow-card">
          <div className="h-44 w-full animate-pulse rounded-md bg-[#EBE6DD]" />
          <div className="mt-3 h-5 w-28 animate-pulse rounded bg-[#F3EFE8]" />
          <div className="mt-2 h-4 w-44 animate-pulse rounded bg-[#F3EFE8]" />
        </div>
      ))}
    </div>
  );
}
