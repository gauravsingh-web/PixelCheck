import React from "react";
import Link from "next/link";
import { FaqAccordion } from "@/components/FaqAccordion";
import { UploadBox } from "@/components/UploadBox";

const STEPS = [
  {
    number: "01",
    title: "Upload",
    body: "Drop in a JPG, PNG, or WEBP file up to 10 MB, pick one from your device, or paste straight from your clipboard.",
  },
  {
    number: "02",
    title: "We analyse",
    body: "We inspect pixel textures, compression patterns, and camera metadata in memory—then discard the file immediately.",
  },
  {
    number: "03",
    title: "You get a plain-English result",
    body: "See a clear verdict, how confident the combined signals are, and the specific reasons behind the call.",
  },
];

export default function HomePage() {
  return (
    <div className="space-y-16 sm:space-y-20">
      {/* Left-aligned editorial hero */}
      <section aria-labelledby="hero-heading" className="max-w-3xl space-y-6">
        <div className="space-y-3">
          <p className="text-xs font-semibold uppercase tracking-[0.12em] text-[#0F766E]">
            Image authenticity screening
          </p>
          <h1
            id="hero-heading"
            className="font-serif text-4xl font-semibold leading-tight text-[#1F1F1F] sm:text-5xl"
          >
            Is this image real?
          </h1>
          <p className="max-w-2xl text-base leading-relaxed text-[#57534E] sm:text-lg">
            Upload a photo to check for common signs of AI generation or manipulation. Get a calm, plain-English reading of the signals—without creating an account or storing your image.
          </p>
        </div>

        <UploadBox />
      </section>

      {/* How it works */}
      <section aria-labelledby="how-it-works-heading" className="space-y-6">
        <div className="border-t border-[#E4DFD5] pt-10">
          <h2 id="how-it-works-heading" className="font-serif text-2xl font-semibold text-[#1F1F1F] sm:text-3xl">
            How it works
          </h2>
          <p className="mt-1.5 text-sm text-[#57534E] sm:text-base">
            Three straightforward steps from upload to readable report.
          </p>
        </div>

        <div className="grid gap-5 md:grid-cols-3">
          {STEPS.map((step) => (
            <article
              key={step.number}
              className="rounded-lg border border-[#E4DFD5] bg-white p-6 shadow-card"
            >
              <span className="font-serif text-sm font-semibold text-[#0F766E]">
                {step.number}
              </span>
              <h3 className="mt-2 font-serif text-xl font-semibold text-[#1F1F1F]">
                {step.title}
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[#57534E]">
                {step.body}
              </p>
            </article>
          ))}
        </div>
      </section>

      {/* Honest note on accuracy limits */}
      <section aria-labelledby="accuracy-note-heading">
        <div className="rounded-lg border border-[#E4DFD5] bg-[#F3EFE8] p-6 sm:p-8">
          <h2 id="accuracy-note-heading" className="font-serif text-xl font-semibold text-[#1F1F1F] sm:text-2xl">
            An honest note on accuracy
          </h2>
          <p className="mt-2.5 max-w-3xl text-sm leading-relaxed text-[#57534E] sm:text-base">
            PixelCheck is a screening tool, not a forensic guarantee. No detector catches every synthetic image, and routine photo edits, filters, screenshots, or social-media compression can cause a real photograph to score as uncertain or synthetic. When signals sit between 40% and 60%, we report &ldquo;Not sure&rdquo; rather than guessing.
          </p>
          <div className="mt-4">
            <Link
              href="/about#limitations"
              className="text-sm font-medium text-[#0F766E] underline decoration-[#B7DAD6] underline-offset-4 hover:text-[#0D645D]"
            >
              Read more about how detection works and where it falls short
            </Link>
          </div>
        </div>
      </section>

      {/* FAQ accordion */}
      <section aria-labelledby="faq-heading" className="max-w-3xl space-y-5">
        <div>
          <h2 id="faq-heading" className="font-serif text-2xl font-semibold text-[#1F1F1F] sm:text-3xl">
            Common questions
          </h2>
          <p className="mt-1 text-sm text-[#57534E]">
            Plain answers about accuracy, privacy, and supported files.
          </p>
        </div>
        <FaqAccordion />
      </section>
    </div>
  );
}
