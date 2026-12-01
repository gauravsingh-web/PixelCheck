import React from "react";
import Link from "next/link";
import { BRAND } from "@/lib/brand";

export default function AboutPage() {
  return (
    <article className="max-w-3xl space-y-12">
      <header className="space-y-3 border-b border-[#E4DFD5] pb-8">
        <p className="text-xs font-semibold uppercase tracking-[0.12em] text-[#0F766E]">
          About {BRAND.name}
        </p>
        <h1 className="font-serif text-3xl font-semibold text-[#1F1F1F] sm:text-4xl">
          A calm screening tool for checking images
        </h1>
        <p className="text-base leading-relaxed text-[#57534E]">
          {BRAND.name} inspects images—never news articles or text claims—to estimate whether a file looks like an authentic photograph, an AI-generated image, or an unclear case that deserves manual review.
        </p>
      </header>

      <section aria-labelledby="how-detection-works" className="space-y-4">
        <h2 id="how-detection-works" className="font-serif text-2xl font-semibold text-[#1F1F1F]">
          How detection works
        </h2>
        <p className="text-sm leading-relaxed text-[#57534E] sm:text-base">
          Instead of relying on a single signal, {BRAND.name} runs independent checks concurrently and combines their outputs with configured weights:
        </p>
        <ul className="space-y-3 text-sm leading-relaxed text-[#57534E] sm:text-base">
          <li className="rounded-lg border border-[#E4DFD5] bg-white p-4 shadow-card">
            <strong className="font-semibold text-[#1F1F1F]">1. Visual image classification:</strong>{" "}
            A vision model looks at surface textures, lighting coherence, and subtle synthesis artifacts across the frame.
          </li>
          <li className="rounded-lg border border-[#E4DFD5] bg-white p-4 shadow-card">
            <strong className="font-semibold text-[#1F1F1F]">2. Metadata &amp; pixel forensics (supporting evidence):</strong>{" "}
            We check EXIF camera tags, embedded generator labels, Error Level Analysis (ELA) compression patterns, and high-frequency grain statistics. Because messaging platforms routinely strip EXIF data, metadata is never treated as decisive on its own.
          </li>
          <li className="rounded-lg border border-[#E4DFD5] bg-white p-4 shadow-card">
            <strong className="font-semibold text-[#1F1F1F]">3. Optional external verification:</strong>{" "}
            When configured on the server, external detector APIs can be included in the weighted ensemble—and skipped automatically if any service times out.
          </li>
        </ul>
      </section>

      <section id="limitations" aria-labelledby="limitations-heading" className="space-y-4 scroll-mt-8">
        <h2 id="limitations-heading" className="font-serif text-2xl font-semibold text-[#1F1F1F]">
          Important limitations
        </h2>
        <div className="rounded-lg border border-[#E4DFD5] bg-[#F3EFE8] p-5 text-sm leading-relaxed text-[#57534E] sm:p-6 sm:text-base">
          <p>
            <strong className="font-semibold text-[#1F1F1F]">No detector is 100% accurate.</strong>{" "}
            Results are probability estimates, not legal or journalistic proof. Keep these limits in mind:
          </p>
          <ul className="mt-3 list-disc space-y-2 pl-5">
            <li>
              <strong>Re-compression and screenshots:</strong> Sending a real photo through WhatsApp, Instagram, or X shrinks it and strips camera metadata, which can nudge scores toward uncertain.
            </li>
            <li>
              <strong>Heavy retouching:</strong> Skin smoothing, HDR filters, or background blur on real photos can resemble synthetic surface smoothness.
            </li>
            <li>
              <strong>Newer generators:</strong> Newly released image models may produce fewer artifacts that older classifiers recognize.
            </li>
            <li>
              <strong>Why &ldquo;Not sure&rdquo; exists:</strong> Whenever the combined score falls between 40% and 60%, we show &ldquo;Not sure&rdquo; instead of forcing a confident-sounding guess.
            </li>
          </ul>
        </div>
      </section>

      <section id="privacy" aria-labelledby="privacy-heading" className="space-y-3 scroll-mt-8">
        <h2 id="privacy-heading" className="font-serif text-2xl font-semibold text-[#1F1F1F]">
          Privacy &amp; data handling
        </h2>
        <p className="text-sm leading-relaxed text-[#57534E] sm:text-base">
          Uploaded files are validated by content and processed entirely in memory on the server. {BRAND.name} does not save uploaded images to disk, does not use your uploads to train models, and runs without a backend database.
        </p>
        <p className="text-sm leading-relaxed text-[#57534E] sm:text-base">
          Your check history—small thumbnails and report summaries—is stored exclusively inside your own browser&apos;s <code className="rounded bg-[#F3EFE8] px-1.5 py-0.5 text-xs text-[#1F1F1F]">localStorage</code>. You can delete individual items or clear everything at any time from the{" "}
          <Link href="/history" className="font-medium text-[#0F766E] underline underline-offset-4">
            History page
          </Link>
          .
        </p>
      </section>

      <section id="contact" aria-labelledby="contact-heading" className="space-y-3 border-t border-[#E4DFD5] pt-8 scroll-mt-8">
        <h2 id="contact-heading" className="font-serif text-2xl font-semibold text-[#1F1F1F]">
          Contact
        </h2>
        <p className="text-sm leading-relaxed text-[#57534E] sm:text-base">
          Questions, false-positive examples, or newsroom feedback are always welcome. Reach out at{" "}
          <a
            href={`mailto:${BRAND.contactEmail}`}
            className="font-medium text-[#0F766E] underline decoration-[#B7DAD6] underline-offset-4 hover:text-[#0D645D]"
          >
            {BRAND.contactEmail}
          </a>
          .
        </p>
      </section>
    </article>
  );
}
