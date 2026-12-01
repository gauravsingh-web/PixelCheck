"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, ArrowRight, Clipboard, ImageIcon, RefreshCw, Upload, X } from "lucide-react";
import { useAppContext, type PendingUpload } from "@/context/AppContext";
import { BRAND } from "@/lib/brand";
import { FriendlyApiError, inspectImageInBrowser, validateClientFile } from "@/lib/api";
import type { SampleImageOption } from "@/lib/types";
import { formatBytes } from "@/lib/verdict";

export const SAMPLE_IMAGES: SampleImageOption[] = [
  {
    id: "street",
    label: "Outdoor photo",
    caption: "Camera photograph (JPEG)",
    path: "/samples/sample-outdoor.jpg",
    fileName: "sample-outdoor.jpg",
  },
  {
    id: "synthetic",
    label: "AI cafe scene",
    caption: "AI-generated sample (PNG)",
    path: "/samples/sample-synthetic.png",
    fileName: "sample-synthetic.png",
  },
  {
    id: "edited",
    label: "Edited composite",
    caption: "Retouched WEBP without EXIF",
    path: "/samples/sample-composite.webp",
    fileName: "sample-composite.webp",
  },
];

interface UploadBoxProps {
  onStartAnalyze?: (upload: PendingUpload) => void;
  compact?: boolean;
}

export function UploadBox({ onStartAnalyze, compact = false }: UploadBoxProps) {
  const router = useRouter();
  const { pendingUpload, setPendingUpload, clearPendingUpload, showToast } = useAppContext();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isPreparing, setIsPreparing] = useState(false);
  const [loadingSampleId, setLoadingSampleId] = useState<string | null>(null);

  const handleSelectedFile = useCallback(
    async (file: File) => {
      setError(null);
      const check = validateClientFile(file);
      if (!check.valid) {
        setError(check.error);
        return;
      }

      setIsPreparing(true);
      try {
        const inspected = await inspectImageInBrowser(file);
        setPendingUpload({
          file,
          previewUrl: inspected.previewUrl,
          width: inspected.width,
          height: inspected.height,
        });
      } catch (err) {
        const message =
          err instanceof FriendlyApiError
            ? err.message
            : "Could not read that image. Please try another file.";
        setError(message);
      } finally {
        setIsPreparing(false);
      }
    },
    [setPendingUpload]
  );

  // Support Ctrl+V / Cmd+V image paste from clipboard
  useEffect(() => {
    const handlePaste = (event: ClipboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable)) {
        return;
      }

      const items = event.clipboardData?.items;
      if (!items) return;

      for (let i = 0; i < items.length; i += 1) {
        const item = items[i];
        if (item.kind === "file" && item.type.startsWith("image/")) {
          const pasted = item.getAsFile();
          if (pasted) {
            event.preventDefault();
            const ext = pasted.type.split("/")[1] || "png";
            const namedFile =
              pasted.name && pasted.name !== "image.png"
                ? pasted
                : new File([pasted], `pasted-image.${ext === "jpeg" ? "jpg" : ext}`, {
                    type: pasted.type,
                  });
            void handleSelectedFile(namedFile);
            showToast("Image pasted from clipboard.");
            break;
          }
        }
      }
    };

    window.addEventListener("paste", handlePaste);
    return () => window.removeEventListener("paste", handlePaste);
  }, [handleSelectedFile, showToast]);

  const handleFileInputChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      void handleSelectedFile(file);
    }
    // Allow re-selecting the same file path
    event.target.value = "";
  };

  const handleDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file) {
      void handleSelectedFile(file);
    }
  };

  const handleSampleClick = async (sample: SampleImageOption) => {
    setError(null);
    setLoadingSampleId(sample.id);
    try {
      const res = await fetch(sample.path);
      if (!res.ok) {
        throw new Error("Sample unavailable");
      }
      const blob = await res.blob();
      const mimeType =
        blob.type ||
        (sample.fileName.endsWith(".png")
          ? "image/png"
          : sample.fileName.endsWith(".webp")
            ? "image/webp"
            : "image/jpeg");
      const file = new File([blob], sample.fileName, { type: mimeType });
      await handleSelectedFile(file);
    } catch {
      setError("Could not load that sample image right now. Try uploading your own file instead.");
    } finally {
      setLoadingSampleId(null);
    }
  };

  const handleAnalyzeClick = () => {
    if (!pendingUpload) return;
    if (onStartAnalyze) {
      onStartAnalyze(pendingUpload);
    } else {
      router.push("/analyze");
    }
  };

  return (
    <div className="space-y-4">
      <input
        ref={fileInputRef}
        type="file"
        accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
        onChange={handleFileInputChange}
        className="sr-only"
        aria-label="Choose an image file to analyze"
      />

      {error && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-lg border border-[#E7C2B0] bg-[#FEF4EF] px-4 py-3 text-sm text-[#9A3412]"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <p className="flex-1">{error}</p>
          <button
            type="button"
            onClick={() => setError(null)}
            aria-label="Dismiss error"
            className="rounded p-0.5 hover:bg-[#F9E3D8]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      )}

      {pendingUpload ? (
        <div className="rounded-lg border border-[#E4DFD5] bg-white p-4 shadow-card sm:p-6">
          <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
            <div className="relative h-44 w-full shrink-0 overflow-hidden rounded-lg border border-[#E4DFD5] bg-[#FAF8F5] sm:h-40 sm:w-48">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={pendingUpload.previewUrl}
                alt={`Preview of ${pendingUpload.file.name}`}
                className="h-full w-full object-contain"
              />
            </div>

            <div className="min-w-0 flex-1 space-y-3">
              <div>
                <p className="text-xs font-medium uppercase tracking-wider text-[#57534E]">
                  Ready to inspect
                </p>
                <p className="mt-1 truncate text-base font-semibold text-[#1F1F1F]">
                  {pendingUpload.file.name}
                </p>
                <p className="mt-1 text-sm text-[#57534E]">
                  {pendingUpload.width} × {pendingUpload.height} px · {formatBytes(pendingUpload.file.size)}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  onClick={handleAnalyzeClick}
                  className="inline-flex items-center gap-2 rounded-lg bg-[#0F766E] px-5 py-2.5 text-sm font-medium text-white shadow-card transition-colors hover:bg-[#0D645D]"
                >
                  <span>Check this image</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  onClick={() => clearPendingUpload()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#D2CBC0] bg-white px-4 py-2.5 text-sm font-medium text-[#1F1F1F] transition-colors hover:bg-[#FAF8F5]"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Remove / change image</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      ) : (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          className={`rounded-lg border-2 border-dashed bg-white transition-colors shadow-card ${
            compact ? "p-6 sm:p-7" : "p-7 sm:p-10"
          } ${
            isDragging
              ? "border-[#0F766E] bg-[#EEF6F5]"
              : "border-[#D2CBC0] hover:border-[#0F766E]"
          }`}
        >
          <div className="flex flex-col items-start gap-4">
            <div className="flex h-11 w-11 items-center justify-center rounded-lg border border-[#E4DFD5] bg-[#FAF8F5] text-[#0F766E]">
              {isPreparing ? (
                <RefreshCw className="h-5 w-5 animate-spin" aria-hidden="true" />
              ) : (
                <Upload className="h-5 w-5" aria-hidden="true" />
              )}
            </div>

            <div>
              <p className="font-serif text-xl font-semibold text-[#1F1F1F]">
                {isDragging ? "Drop your image here" : "Drop an image to inspect"}
              </p>
              <p className="mt-1.5 text-sm leading-relaxed text-[#57534E]">
                Accepts {BRAND.allowedExtensionsLabel} up to {BRAND.maxFileSizeMb} MB. Your file is checked in memory and never saved on our server.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                disabled={isPreparing}
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-2 rounded-lg bg-[#0F766E] px-4 py-2.5 text-sm font-medium text-white shadow-card transition-colors hover:bg-[#0D645D] disabled:opacity-60"
              >
                <ImageIcon className="h-4 w-4" aria-hidden="true" />
                <span>{isPreparing ? "Reading image..." : "Choose image"}</span>
              </button>

              <span className="inline-flex items-center gap-1.5 text-xs text-[#57534E]">
                <Clipboard className="h-3.5 w-3.5" aria-hidden="true" />
                <span>or paste from clipboard (Ctrl+V / Cmd+V)</span>
              </span>
            </div>
          </div>
        </div>
      )}

      {!pendingUpload && (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <span className="text-xs font-medium text-[#57534E]">Try a sample image:</span>
          {SAMPLE_IMAGES.map((sample) => (
            <button
              key={sample.id}
              type="button"
              disabled={loadingSampleId !== null || isPreparing}
              onClick={() => void handleSampleClick(sample)}
              title={sample.caption}
              className="rounded-lg border border-[#E4DFD5] bg-white px-3 py-1.5 text-xs font-medium text-[#1F1F1F] transition-colors hover:border-[#0F766E] hover:text-[#0F766E] disabled:opacity-50"
            >
              {loadingSampleId === sample.id ? "Loading..." : sample.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
