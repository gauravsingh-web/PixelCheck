"use client";

import React, { useState } from "react";
import { ChevronDown } from "lucide-react";

const FAQ_ITEMS = [
  {
    q: "How accurate is this tool?",
    a: "No image detector is 100% accurate. PixelCheck combines a vision model with metadata and compression checks to surface clear signals, but screenshots, heavy social-media compression, or newer image generators can produce uncertain or wrong results. Always treat the verdict as a starting clue, not final proof.",
  },
  {
    q: "What happens to the photos I upload?",
    a: "Uploaded images are inspected in memory on the server and discarded right after the check finishes. We do not save your photos on the server or build a database. Your check history lives only in your own browser's localStorage.",
  },
  {
    q: 'Why does it sometimes say "Not sure"?',
    a: "When the combined signal score lands between 40% and 60%, we show \"Not sure\" instead of guessing. That commonly happens with heavily compressed images, screenshots of photos, or real photos edited with smoothing filters.",
  },
  {
    q: "Can removing camera EXIF metadata make a real photo look AI-generated?",
    a: "By itself, no. Platforms like WhatsApp, X, and Instagram strip EXIF data automatically from real camera photos. PixelCheck treats missing EXIF as weak supporting context rather than proof on its own.",
  },
  {
    q: "Which file formats and sizes are accepted?",
    a: "You can upload JPG, PNG, or WEBP images up to 10 MB. You can drag and drop a file, pick one from your device, or paste an image straight from your clipboard.",
  },
];

export function FaqAccordion() {
  const [openIndex, setOpenIndex] = useState<number | null>(0);

  return (
    <div className="divide-y divide-[#E4DFD5] rounded-lg border border-[#E4DFD5] bg-white shadow-card">
      {FAQ_ITEMS.map((item, idx) => {
        const isOpen = openIndex === idx;
        const panelId = `faq-panel-${idx}`;
        const buttonId = `faq-button-${idx}`;
        return (
          <div key={item.q}>
            <h3>
              <button
                id={buttonId}
                type="button"
                aria-expanded={isOpen}
                aria-controls={panelId}
                onClick={() => setOpenIndex(isOpen ? null : idx)}
                className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left font-sans text-base font-medium text-[#1F1F1F] transition-colors hover:bg-[#FAF8F5]"
              >
                <span>{item.q}</span>
                <ChevronDown
                  className={`h-4 w-4 shrink-0 text-[#57534E] transition-transform duration-200 ${
                    isOpen ? "rotate-180 text-[#0F766E]" : ""
                  }`}
                  aria-hidden="true"
                />
              </button>
            </h3>
            {isOpen && (
              <div
                id={panelId}
                role="region"
                aria-labelledby={buttonId}
                className="px-5 pb-4 text-sm leading-relaxed text-[#57534E]"
              >
                {item.a}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
