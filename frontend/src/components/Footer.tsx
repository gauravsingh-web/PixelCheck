import React from "react";
import Link from "next/link";
import { BRAND } from "@/lib/brand";

export function Footer() {
  return (
    <footer className="no-print mt-16 border-t border-[#E4DFD5] bg-[#FAF8F5]">
      <div className="mx-auto flex max-w-5xl flex-col gap-4 px-4 py-8 text-sm text-[#57534E] sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div>
          <p className="font-medium text-[#1F1F1F]">{BRAND.name}</p>
          <p className="mt-1 text-xs leading-relaxed text-[#57534E]">
            A screening tool for checking images. Results are probability estimates, not proof.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-5 text-sm">
          <Link href="/about#privacy" className="underline decoration-[#D2CBC0] underline-offset-4 hover:text-[#0F766E]">
            Privacy
          </Link>
          <Link href="/about#limitations" className="underline decoration-[#D2CBC0] underline-offset-4 hover:text-[#0F766E]">
            Limitations
          </Link>
          <Link href="/about#contact" className="underline decoration-[#D2CBC0] underline-offset-4 hover:text-[#0F766E]">
            Contact
          </Link>
        </div>
      </div>
    </footer>
  );
}
