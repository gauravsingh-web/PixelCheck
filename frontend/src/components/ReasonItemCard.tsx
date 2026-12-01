"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import { Info } from "lucide-react";
import type { ReasonItem } from "@/lib/types";

interface ReasonItemCardProps {
  reason: ReasonItem;
}

export function ReasonItemCard({ reason }: ReasonItemCardProps) {
  const [pinned, setPinned] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const pointerDownRef = useRef(false);
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const tooltipId = useId();

  const open = pinned || hovered || focused;

  const strengthLabel =
    reason.weight >= 0.4 ? "Stronger signal" : reason.weight >= 0.2 ? "Supporting signal" : "Minor cue";

  useEffect(() => {
    if (!pinned) return;
    const handleOutsideClick = (event: MouseEvent) => {
      if (wrapperRef.current && !wrapperRef.current.contains(event.target as Node)) {
        setPinned(false);
        setHovered(false);
        setFocused(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setPinned(false);
        setHovered(false);
        setFocused(false);
      }
    };
    document.addEventListener("mousedown", handleOutsideClick);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [pinned]);

  return (
    <li className="rounded-lg border border-[#E4DFD5] bg-white px-4 py-3.5 transition-colors hover:border-[#D2CBC0]">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-medium text-[#1F1F1F]">{reason.title}</span>
            <span className="rounded border border-[#E4DFD5] bg-[#FAF8F5] px-1.5 py-0.5 text-[11px] font-medium text-[#57534E]">
              {strengthLabel}
            </span>
          </div>
          <p className="mt-1 text-sm leading-relaxed text-[#57534E]">{reason.detail}</p>
        </div>

        <div
          ref={wrapperRef}
          className="relative shrink-0"
          onMouseEnter={() => setHovered(true)}
          onMouseLeave={() => setHovered(false)}
        >
          <button
            type="button"
            aria-expanded={open}
            aria-controls={tooltipId}
            aria-label={`More context about: ${reason.title}`}
            onPointerDown={() => {
              pointerDownRef.current = true;
            }}
            onFocus={() => {
              if (!pointerDownRef.current) {
                setFocused(true);
              }
              pointerDownRef.current = false;
            }}
            onBlur={() => {
              setFocused(false);
            }}
            onClick={() => {
              setPinned((prev) => {
                const next = !prev;
                if (!next) {
                  setHovered(false);
                  setFocused(false);
                }
                return next;
              });
            }}
            className="no-print inline-flex h-8 w-8 items-center justify-center rounded-md border border-[#E4DFD5] bg-[#FAF8F5] text-[#57534E] transition-colors hover:border-[#0F766E] hover:text-[#0F766E]"
          >
            <Info className="h-4 w-4" aria-hidden="true" />
          </button>

          {open && (
            <div
              id={tooltipId}
              role="tooltip"
              className="no-print absolute right-0 top-10 z-30 w-64 rounded-lg border border-[#D2CBC0] bg-white p-3 text-xs leading-relaxed text-[#1F1F1F] shadow-card sm:w-72"
            >
              <p className="font-semibold text-[#1F1F1F]">Why we check this</p>
              <p className="mt-1 text-[#57534E]">{reason.detail}</p>
              <p className="mt-1.5 border-t border-[#E4DFD5] pt-1.5 text-[11px] text-[#78716C]">
                Individual clues are never conclusive on their own—social media compression or photo edits can shift them.
              </p>
            </div>
          )}
        </div>
      </div>
    </li>
  );
}
