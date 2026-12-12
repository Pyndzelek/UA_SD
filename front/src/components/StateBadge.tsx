import type { StationState } from "@/lib/api/types";

const STYLES: Record<StationState, string> = {
  AVAILABLE: "bg-green-400",
  WATERING: "bg-green-400 animate-blink",
  OUT_OF_SERVICE: "bg-orange-300",
  LEAK: "bg-red-400 text-white",
  DISCONNECTED: "bg-zinc-300",
};

const LABELS: Partial<Record<StationState, string>> = {
  OUT_OF_SERVICE: "Out of Service",
};

export default function StateBadge({ state }: { state: StationState }) {
  return (
    <span
      className={`inline-block rounded px-2 py-0.5 text-sm font-medium ${STYLES[state]}`}
    >
      {LABELS[state] ?? state}
    </span>
  );
}
