export type Verdict = "real" | "ai_generated" | "uncertain";

export interface ReasonItem {
  title: string;
  detail: string;
  weight: number;
}

export interface ImageMetadata {
  width: number;
  height: number;
  format: string;
  sizeBytes: number;
  hasExif: boolean;
  exifSummary: string;
}

export interface RealityDefenderModelResult {
  name: string;
  status: string;
  score?: number | null;
  aiProbability?: number | null;
}

export interface RealityDefenderDetails {
  status: string;
  aiProbability: number;
  models: RealityDefenderModelResult[];
}

export interface ProviderSummary {
  name: string;
  score: number;
  status: "ok" | "failed";
  aiProbability?: number | null;
  overallStatus?: string | null;
  models?: RealityDefenderModelResult[] | null;
}

export interface DetectResponse {
  verdict: Verdict;
  confidence: number;
  reasons: ReasonItem[];
  metadata: ImageMetadata;
  providers: ProviderSummary[];
  realityDefender?: RealityDefenderDetails | null;
  processingMs: number;
}

export interface HistoryEntry {
  id: string;
  createdAt: string;
  fileName: string;
  thumbnailDataUrl: string;
  result: DetectResponse;
}

export interface SampleImageOption {
  id: string;
  label: string;
  caption: string;
  path: string;
  fileName: string;
}
