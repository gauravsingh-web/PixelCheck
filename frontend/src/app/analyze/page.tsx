"use client";

import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { AlertCircle, ArrowLeft, RefreshCw } from "lucide-react";
import { ResultView } from "@/components/ResultView";
import { AnalyzeSkeleton } from "@/components/SkeletonLoader";
import { UploadBox } from "@/components/UploadBox";
import { useAppContext, type PendingUpload } from "@/context/AppContext";
import { detectImage, FriendlyApiError } from "@/lib/api";
import {
  createThumbnailDataUrl,
  decodeSharedReport,
  encodeSharedReport,
  getHistoryEntry,
  saveHistoryEntry,
} from "@/lib/history";
import type { DetectResponse, HistoryEntry } from "@/lib/types";
import { formatBytes } from "@/lib/verdict";

const LOADING_MESSAGES = [
  "Reading image headers...",
  "Checking texture and fine grain...",
  "Checking compression and metadata...",
  "Running visual classifier...",
  "Combining signals into a plain-English summary...",
];

function readFileAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => resolve(typeof reader.result === "string" ? reader.result : "");
    reader.onerror = () => resolve("");
    reader.readAsDataURL(file);
  });
}

function AnalyzePageContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const idParam = searchParams.get("id");

  const { pendingUpload, clearPendingUpload, showToast } = useAppContext();

  const [status, setStatus] = useState<"idle" | "loading" | "done" | "error">("idle");
  const [loadingStepIndex, setLoadingStepIndex] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [activeFileName, setActiveFileName] = useState("");
  const [activePreviewUrl, setActivePreviewUrl] = useState<string | null>(null);
  const [activeFile, setActiveFile] = useState<File | null>(null);
  const [activeDimensions, setActiveDimensions] = useState<{ width: number; height: number } | null>(null);
  const [result, setResult] = useState<DetectResponse | null>(null);
  const [createdAt, setCreatedAt] = useState<string>("");
  const [shareUrl, setShareUrl] = useState<string>("");

  const inFlightRef = useRef<boolean>(false);
  const loadedIdRef = useRef<string | null>(null);

  // Cycle calm progress phrases during loading
  useEffect(() => {
    if (status !== "loading") return;
    const timer = setInterval(() => {
      setLoadingStepIndex((prev) => (prev + 1) % LOADING_MESSAGES.length);
    }, 1600);
    return () => clearInterval(timer);
  }, [status]);

  const runAnalysis = useCallback(
    async (upload: PendingUpload) => {
      if (inFlightRef.current) return;
      inFlightRef.current = true;

      setActiveFile(upload.file);
      setActiveFileName(upload.file.name);
      setActiveDimensions({ width: upload.width, height: upload.height });
      setStatus("loading");
      setLoadingStepIndex(0);
      setErrorMessage(null);
      setResult(null);

      // Read a stable data URL so previews never break across React StrictMode remounts
      const stablePreview = await readFileAsDataUrl(upload.file);
      if (stablePreview) {
        setActivePreviewUrl(stablePreview);
      }

      try {
        const detectResult = await detectImage(upload.file);
        const nowIso = new Date().toISOString();
        const entryId =
          typeof crypto !== "undefined" && crypto.randomUUID
            ? crypto.randomUUID()
            : `chk-${Date.now()}`;

        const thumbnailDataUrl = await createThumbnailDataUrl(upload.file);
        if (!stablePreview && thumbnailDataUrl) {
          setActivePreviewUrl(thumbnailDataUrl);
        }
        const entry: HistoryEntry = {
          id: entryId,
          createdAt: nowIso,
          fileName: upload.file.name,
          thumbnailDataUrl,
          result: detectResult,
        };
        saveHistoryEntry(entry);
        loadedIdRef.current = entryId;

        const encoded = encodeSharedReport({
          fileName: upload.file.name,
          createdAt: nowIso,
          result: detectResult,
        });
        const nextUrl = encoded ? `/analyze?id=${entryId}#r=${encoded}` : `/analyze?id=${entryId}`;
        if (typeof window !== "undefined") {
          window.history.replaceState(null, "", nextUrl);
          setShareUrl(`${window.location.origin}${nextUrl}`);
        }

        setResult(detectResult);
        setCreatedAt(nowIso);
        setStatus("done");
      } catch (err) {
        const message =
          err instanceof FriendlyApiError
            ? err.message
            : "We couldn't complete this check right now. Please try again.";
        setErrorMessage(message);
        setStatus("error");
        showToast(message, "error");
      } finally {
        inFlightRef.current = false;
      }
    },
    [showToast]
  );

  // Consume pending upload once, or load saved/shared report
  useEffect(() => {
    if (pendingUpload) {
      const upload = pendingUpload;
      clearPendingUpload();
      void runAnalysis(upload);
      return;
    }

    if (inFlightRef.current) return;

    if (idParam && loadedIdRef.current !== idParam) {
      const saved = getHistoryEntry(idParam);
      if (saved) {
        loadedIdRef.current = idParam;
        setActiveFileName(saved.fileName);
        setActivePreviewUrl(saved.thumbnailDataUrl || null);
        setResult(saved.result);
        setCreatedAt(saved.createdAt);
        if (typeof window !== "undefined") {
          setShareUrl(window.location.href);
        }
        setStatus("done");
        return;
      }
    }

    // Fallback: decode shared report from URL hash (#r=...)
    if (
      status === "idle" &&
      typeof window !== "undefined" &&
      window.location.hash.startsWith("#r=")
    ) {
      const encoded = window.location.hash.slice(3);
      const decoded = decodeSharedReport(encoded);
      if (decoded) {
        setActiveFileName(decoded.fileName);
        setActivePreviewUrl(null);
        setResult(decoded.result);
        setCreatedAt(decoded.createdAt);
        setShareUrl(window.location.href);
        setStatus("done");
      }
    }
  }, [clearPendingUpload, idParam, pendingUpload, runAnalysis, status]);

  const handleRetry = () => {
    if (!activeFile || !activeDimensions) {
      router.push("/");
      return;
    }
    const retryUrl = URL.createObjectURL(activeFile);
    void runAnalysis({
      file: activeFile,
      previewUrl: retryUrl,
      width: activeDimensions.width,
      height: activeDimensions.height,
    });
  };

  const handleCheckAnother = () => {
    clearPendingUpload();
    setResult(null);
    setStatus("idle");
    router.push("/");
  };

  if (status === "loading") {
    return (
      <div className="space-y-8">
        <div className="rounded-lg border border-[#E4DFD5] bg-white p-5 shadow-card sm:p-6">
          <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
            {activePreviewUrl && (
              <div className="h-36 w-full shrink-0 overflow-hidden rounded-lg border border-[#E4DFD5] bg-[#FAF8F5] sm:w-44">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={activePreviewUrl}
                  alt={`Preview of ${activeFileName}`}
                  className="h-full w-full object-contain"
                />
              </div>
            )}

            <div className="space-y-2">
              <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#0F766E]">
                <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                <span>Checking image</span>
              </div>
              <h1 className="font-serif text-2xl font-semibold text-[#1F1F1F] sm:text-3xl">
                {LOADING_MESSAGES[loadingStepIndex]}
              </h1>
              <p className="text-sm text-[#57534E]">
                {activeFileName}
                {activeFile ? ` · ${formatBytes(activeFile.size)}` : ""}
              </p>
            </div>
          </div>
        </div>

        <AnalyzeSkeleton />
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="mx-auto max-w-2xl space-y-6">
        <div
          role="alert"
          className="rounded-lg border border-[#E7C2B0] bg-white p-6 shadow-card sm:p-8"
        >
          <div className="flex items-start gap-3">
            <AlertCircle className="mt-1 h-5 w-5 shrink-0 text-[#9A3412]" aria-hidden="true" />
            <div className="space-y-2">
              <h1 className="font-serif text-2xl font-semibold text-[#1F1F1F]">
                We couldn&apos;t finish this check
              </h1>
              <p className="text-sm leading-relaxed text-[#57534E] sm:text-base">
                {errorMessage || "Something went wrong while inspecting this image. Please try again."}
              </p>
            </div>
          </div>

          <div className="mt-6 flex flex-wrap gap-3">
            {activeFile && (
              <button
                type="button"
                onClick={handleRetry}
                className="inline-flex items-center gap-2 rounded-lg bg-[#0F766E] px-4 py-2.5 text-sm font-medium text-white shadow-card transition-colors hover:bg-[#0D645D]"
              >
                <RefreshCw className="h-4 w-4" aria-hidden="true" />
                <span>Try again</span>
              </button>
            )}
            <Link
              href="/"
              onClick={() => clearPendingUpload()}
              className="inline-flex items-center gap-2 rounded-lg border border-[#D2CBC0] bg-white px-4 py-2.5 text-sm font-medium text-[#1F1F1F] transition-colors hover:bg-[#FAF8F5]"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              <span>Choose another image</span>
            </Link>
          </div>
        </div>
      </div>
    );
  }

  if (status === "done" && result) {
    return (
      <ResultView
        fileName={activeFileName || "Checked image"}
        previewUrl={activePreviewUrl}
        createdAt={createdAt || new Date().toISOString()}
        result={result}
        shareUrl={shareUrl}
        onCheckAnother={handleCheckAnother}
      />
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="font-serif text-3xl font-semibold text-[#1F1F1F]">
          Check an image
        </h1>
        <p className="mt-2 text-sm leading-relaxed text-[#57534E] sm:text-base">
          No image is currently loaded. Upload or paste a photo below to run an inspection, or browse your{" "}
          <Link href="/history" className="font-medium text-[#0F766E] underline underline-offset-4">
            saved history
          </Link>
          .
        </p>
      </div>

      <UploadBox compact onStartAnalyze={(upload) => void runAnalysis(upload)} />
    </div>
  );
}

export default function AnalyzePage() {
  return (
    <Suspense fallback={<AnalyzeSkeleton />}>
      <AnalyzePageContent />
    </Suspense>
  );
}
