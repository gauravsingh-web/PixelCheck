import { BRAND } from "./brand";
import type { DetectResponse } from "./types";

export const MAX_FILE_SIZE_BYTES = BRAND.maxFileSizeMb * 1024 * 1024;
const ALLOWED_MIME_TYPES = new Set(["image/jpeg", "image/jpg", "image/png", "image/webp"]);
const ALLOWED_EXTENSIONS = /\.(jpe?g|png|webp)$/i;

const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL?.trim() || "http://localhost:8000").replace(
  /\/+$/,
  ""
);

export class FriendlyApiError extends Error {
  constructor(message: string, public readonly code: string = "UNKNOWN") {
    super(message);
    this.name = "FriendlyApiError";
  }
}

export function validateClientFile(file: File): { valid: true } | { valid: false; error: string } {
  if (!file || file.size === 0) {
    return { valid: false, error: "That file appears to be empty. Please choose another image." };
  }

  if (file.size > MAX_FILE_SIZE_BYTES) {
    return {
      valid: false,
      error: `This file is larger than ${BRAND.maxFileSizeMb} MB. Try compressing or resizing it before uploading.`,
    };
  }

  const mimeOk = file.type ? ALLOWED_MIME_TYPES.has(file.type.toLowerCase()) : false;
  const extOk = ALLOWED_EXTENSIONS.test(file.name || "");
  if (!mimeOk && !extOk) {
    return {
      valid: false,
      error: `Unsupported file type. Please upload a ${BRAND.allowedExtensionsLabel} image.`,
    };
  }

  return { valid: true };
}

export async function inspectImageInBrowser(
  file: File
): Promise<{ width: number; height: number; previewUrl: string }> {
  const previewUrl = URL.createObjectURL(file);
  try {
    const dimensions = await new Promise<{ width: number; height: number }>((resolve, reject) => {
      const img = new Image();
      img.onload = () => {
        if (img.naturalWidth < 1 || img.naturalHeight < 1) {
          reject(new Error("Invalid dimensions"));
          return;
        }
        resolve({ width: img.naturalWidth, height: img.naturalHeight });
      };
      img.onerror = () => reject(new Error("Unreadable image"));
      img.src = previewUrl;
    });
    return { ...dimensions, previewUrl };
  } catch {
    URL.revokeObjectURL(previewUrl);
    throw new FriendlyApiError(
      "We could not open that image. It may be corrupted or in an unsupported format.",
      "CORRUPTED_FILE"
    );
  }
}

function mapHttpError(status: number, serverCode?: string, serverError?: string): FriendlyApiError {
  if (status === 413 || serverCode === "FILE_TOO_LARGE") {
    return new FriendlyApiError(
      `This image exceeds the ${BRAND.maxFileSizeMb} MB size limit. Please upload a smaller image.`,
      "FILE_TOO_LARGE"
    );
  }
  if (status === 415 || serverCode === "UNSUPPORTED_TYPE") {
    return new FriendlyApiError(
      `Unsupported file format. Please upload a valid ${BRAND.allowedExtensionsLabel} image.`,
      "UNSUPPORTED_TYPE"
    );
  }
  if (status === 429 || serverCode === "RATE_LIMITED") {
    return new FriendlyApiError(
      "Too many checks in a short time. Please wait a minute and try again.",
      "RATE_LIMITED"
    );
  }
  if (status === 400) {
    if (serverCode === "CORRUPTED_FILE" || serverCode === "EMPTY_FILE") {
      return new FriendlyApiError(
        serverError || "We could not read this image file. It may be corrupted or incomplete.",
        serverCode
      );
    }
    return new FriendlyApiError(
      "The file could not be accepted. Make sure it is a valid JPG, PNG, or WEBP image.",
      "BAD_REQUEST"
    );
  }
  if (status >= 500) {
    return new FriendlyApiError(
      "The analysis service is temporarily unavailable. Please try again in a moment.",
      "SERVER_ERROR"
    );
  }
  return new FriendlyApiError(
    "We couldn't complete the check right now. Please try again.",
    "REQUEST_FAILED"
  );
}

export async function detectImage(
  file: File,
  externalSignal?: AbortSignal
): Promise<DetectResponse> {
  const controller = new AbortController();
  let timedOut = false;

  const timeoutId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, 65_000);

  const forwardAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      clearTimeout(timeoutId);
      throw new FriendlyApiError("Check cancelled.", "ABORTED");
    }
    externalSignal.addEventListener("abort", forwardAbort, { once: true });
  }

  try {
    const formData = new FormData();
    formData.append("file", file, file.name || "image.jpg");

    const response = await fetch(`${API_BASE_URL}/api/detect`, {
      method: "POST",
      body: formData,
      signal: controller.signal,
    });

    if (!response.ok) {
      let code: string | undefined;
      let message: string | undefined;
      try {
        const body = (await response.json()) as { code?: string; error?: string };
        code = typeof body.code === "string" ? body.code : undefined;
        message = typeof body.error === "string" ? body.error : undefined;
      } catch {
        // Ignore invalid error JSON and fall back to friendly status text
      }
      throw mapHttpError(response.status, code, message);
    }

    const data = (await response.json()) as DetectResponse;
    if (!data || typeof data.verdict !== "string" || typeof data.confidence !== "number") {
      throw new FriendlyApiError(
        "The server returned an unexpected response. Please try again.",
        "INVALID_RESPONSE"
      );
    }
    return data;
  } catch (err) {
    if (err instanceof FriendlyApiError) {
      throw err;
    }
    if (timedOut) {
      throw new FriendlyApiError(
        "The check took longer than expected and timed out. Please try again.",
        "TIMEOUT"
      );
    }
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new FriendlyApiError("Analysis cancelled.", "ABORTED");
    }
    throw new FriendlyApiError(
      "Could not connect to the analysis server. Please check that the backend is running and try again.",
      "NETWORK_ERROR"
    );
  } finally {
    clearTimeout(timeoutId);
    if (externalSignal) {
      externalSignal.removeEventListener("abort", forwardAbort);
    }
  }
}
