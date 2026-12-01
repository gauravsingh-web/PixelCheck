import type { Verdict } from "./types";

export interface VerdictPresentation {
  label: string;
  shortNote: string;
  badgeClasses: string;
  panelClasses: string;
  barColor: string;
}

export function getVerdictPresentation(verdict: Verdict, confidence: number): VerdictPresentation {
  if (verdict === "real") {
    const realLikelihood = Math.max(0, 100 - confidence);
    return {
      label: "Likely real",
      shortNote: `Most signals point to an authentic photograph (estimated ${realLikelihood}% real likelihood, ${confidence}% synthetic signal).`,
      badgeClasses: "bg-[#EEF6F5] text-[#0F766E] border-[#B7DAD6]",
      panelClasses: "border-[#B7DAD6] bg-[#F7FBFA]",
      barColor: "bg-[#0F766E]",
    };
  }

  if (verdict === "ai_generated") {
    return {
      label: "Likely AI-generated",
      shortNote: `Several visual and structural signals match synthetic or heavily altered images (estimated ${confidence}% AI-generation likelihood).`,
      badgeClasses: "bg-[#FDF2EC] text-[#9A3412] border-[#E7C2B0]",
      panelClasses: "border-[#E7C2B0] bg-[#FEF9F6]",
      barColor: "bg-[#B45309]",
    };
  }

  return {
    label: "Not sure",
    shortNote: `Signals sit in the uncertain 40–60% range (${confidence}%). Compression, filters, or lighting make this hard to call reliably.`,
    badgeClasses: "bg-[#FEF8EB] text-[#92400E] border-[#E5CFA0]",
    panelClasses: "border-[#E5CFA0] bg-[#FFFDF7]",
    barColor: "bg-[#B45309]",
  };
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  return `${(kb / 1024).toFixed(2)} MB`;
}

export function formatDateTime(iso: string): string {
  try {
    return new Intl.DateTimeFormat(undefined, {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function formatProviderName(name: string): string {
  switch (name.toLowerCase()) {
    case "reality_defender":
      return "Reality Defender";
    case "local":
      return "Visual classifier";
    case "forensics":
      return "Metadata & pixel forensics";
    case "external":
      return "External detector API";
    default:
      return name;
  }
}
