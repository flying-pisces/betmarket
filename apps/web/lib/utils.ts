import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatVolume(v: number | null): string {
  if (v === null || v === undefined) return "—";
  if (v >= 1_000_000) return `$${(v / 1_000_000).toFixed(1)}M`;
  if (v >= 1_000) return `$${(v / 1_000).toFixed(0)}K`;
  return `$${v.toFixed(0)}`;
}

export function formatProbability(p: number | null): string {
  if (p === null || p === undefined) return "—";
  return `${(p * 100).toFixed(1)}%`;
}

export function formatTimeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

export const SIGNAL_TYPE_LABELS: Record<string, string> = {
  volume_spike: "Volume Spike",
  liquidity_surge: "Liquidity Surge",
  price_move: "Price Move",
  high_conviction: "High Conviction",
  fed_policy: "Fed Policy",
  econ_indicator: "Econ Indicator",
  election_trade: "Election Trade",
  geopolitical: "Geopolitical",
};

export const DIRECTION_COLORS: Record<string, string> = {
  bullish: "text-emerald-400",
  bearish: "text-red-400",
  cautious: "text-yellow-400",
  watch: "text-blue-400",
};

export const CATEGORY_LABELS: Record<string, string> = {
  fed_policy: "Fed Policy",
  economic: "Economic",
  election: "Election",
  geopolitical: "Geopolitical",
  crypto: "Crypto",
  sports: "Sports",
  other: "Other",
};
