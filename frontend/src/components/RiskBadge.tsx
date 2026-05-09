import type { RiskLevel } from "@/types/api";

const COLOUR_MAP: Record<RiskLevel, string> = {
  LOW: "bg-green-100 text-green-700",
  MEDIUM: "bg-yellow-100 text-yellow-700",
  HIGH: "bg-orange-100 text-orange-700",
  CRITICAL: "bg-red-100 text-red-700",
};

export function RiskBadge({ level }: { level: RiskLevel }) {
  return (
    <span
      className={`text-xs font-semibold px-2 py-0.5 rounded-full ${COLOUR_MAP[level]}`}
    >
      {level}
    </span>
  );
}
