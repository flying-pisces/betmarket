"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { marketsApi, signalsApi, Market, Signal } from "@/lib/api";
import { formatVolume, formatProbability, formatTimeAgo, SIGNAL_TYPE_LABELS, DIRECTION_COLORS, CATEGORY_LABELS } from "@/lib/utils";

export default function Dashboard() {
  const [markets, setMarkets] = useState<Market[]>([]);
  const [signals, setSignals] = useState<Signal[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<"signals" | "markets">("signals");

  useEffect(() => {
    Promise.all([
      marketsApi.list({ limit: 20 }),
      signalsApi.list({ limit: 20 }),
    ]).then(([mRes, sRes]) => {
      setMarkets(mRes.data);
      setSignals(sRes.data);
    }).catch(() => {
      // Show demo data if not authenticated
    }).finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-gray-950 text-white">
      {/* Header */}
      <header className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-6">
          <Link href="/" className="text-lg font-bold">BetMarket</Link>
          <nav className="hidden md:flex gap-4 text-sm text-gray-400">
            <button
              onClick={() => setActiveTab("signals")}
              className={activeTab === "signals" ? "text-white" : "hover:text-white transition-colors"}
            >
              Signals
            </button>
            <button
              onClick={() => setActiveTab("markets")}
              className={activeTab === "markets" ? "text-white" : "hover:text-white transition-colors"}
            >
              Markets
            </button>
          </nav>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5 text-xs text-gray-500">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
            Live
          </div>
          <Link href="/pricing" className="text-sm bg-indigo-600 hover:bg-indigo-500 px-3 py-1.5 rounded-lg transition-colors">
            Upgrade
          </Link>
        </div>
      </header>

      <div className="max-w-6xl mx-auto px-6 py-8">
        {loading ? (
          <div className="flex items-center justify-center h-64 text-gray-500">Loading...</div>
        ) : activeTab === "signals" ? (
          <SignalsFeed signals={signals} />
        ) : (
          <MarketsTable markets={markets} />
        )}
      </div>
    </div>
  );
}

function SignalsFeed({ signals }: { signals: Signal[] }) {
  if (signals.length === 0) {
    return (
      <div className="text-center py-20 text-gray-500">
        <p className="text-lg mb-2">No signals yet</p>
        <p className="text-sm">The sync worker will populate signals once running.</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-semibold">Recent Signals</h1>
        <Link href="/signals/fed-policy" className="text-sm text-indigo-400 hover:text-indigo-300">
          Fed Policy only →
        </Link>
      </div>
      {signals.map((signal) => (
        <SignalRow key={signal.id} signal={signal} />
      ))}
    </div>
  );
}

function SignalRow({ signal }: { signal: Signal }) {
  const typeLabel = SIGNAL_TYPE_LABELS[signal.signal_type] || signal.signal_type;

  const badgeColors: Record<string, string> = {
    fed_policy: "bg-purple-900/60 text-purple-300 border-purple-700/50",
    econ_indicator: "bg-blue-900/60 text-blue-300 border-blue-700/50",
    election_trade: "bg-yellow-900/60 text-yellow-300 border-yellow-700/50",
    volume_spike: "bg-orange-900/60 text-orange-300 border-orange-700/50",
    high_conviction: "bg-green-900/60 text-green-300 border-green-700/50",
    geopolitical: "bg-red-900/60 text-red-300 border-red-700/50",
  };

  return (
    <div className="border border-gray-800 rounded-xl p-5 bg-gray-900/40 space-y-3">
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-center gap-2 flex-wrap">
          <span className={`text-xs font-medium px-2.5 py-1 rounded-full border ${badgeColors[signal.signal_type] || "bg-gray-800 text-gray-300 border-gray-700"}`}>
            {typeLabel}
          </span>
          {signal.confidence_score && (
            <span className="text-xs text-gray-500">
              {Math.round(signal.confidence_score * 100)}% confidence
            </span>
          )}
        </div>
        <span className="text-xs text-gray-500 shrink-0">{formatTimeAgo(signal.created_at)}</span>
      </div>

      <h3 className="font-semibold text-sm">{signal.title}</h3>
      <p className="text-xs text-gray-400 leading-relaxed whitespace-pre-line">{signal.body}</p>

      {signal.financial_impact && signal.financial_impact.length > 0 && (
        <div className="flex gap-2 flex-wrap pt-1">
          {signal.financial_impact.map((fi, i) => (
            <span key={i} className="text-xs font-mono bg-gray-800 px-2 py-0.5 rounded">
              <span className="text-gray-300">{fi.ticker}</span>{" "}
              <span className={DIRECTION_COLORS[fi.direction] || "text-gray-400"}>{fi.direction}</span>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

function MarketsTable({ markets }: { markets: Market[] }) {
  return (
    <div>
      <h1 className="text-xl font-semibold mb-6">Active Markets</h1>
      <div className="border border-gray-800 rounded-xl overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-800 bg-gray-900/50">
              <th className="text-left px-4 py-3 text-gray-400 font-medium">Market</th>
              <th className="text-left px-4 py-3 text-gray-400 font-medium hidden md:table-cell">Category</th>
              <th className="text-right px-4 py-3 text-gray-400 font-medium">Yes</th>
              <th className="text-right px-4 py-3 text-gray-400 font-medium hidden sm:table-cell">Vol 24h</th>
              <th className="text-left px-4 py-3 text-gray-400 font-medium hidden lg:table-cell">Assets</th>
            </tr>
          </thead>
          <tbody>
            {markets.map((m, i) => (
              <tr key={m.id} className={`border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors ${i === markets.length - 1 ? "border-0" : ""}`}>
                <td className="px-4 py-3">
                  <div>
                    <div className="font-medium text-white text-xs leading-snug line-clamp-2 max-w-sm">{m.title}</div>
                    <div className="text-gray-500 text-xs mt-0.5 capitalize">{m.platform}</div>
                  </div>
                </td>
                <td className="px-4 py-3 hidden md:table-cell">
                  <span className="text-gray-400 text-xs">{CATEGORY_LABELS[m.category] || m.category}</span>
                </td>
                <td className="px-4 py-3 text-right">
                  <span className="font-mono font-semibold text-white">
                    {formatProbability(m.yes_price)}
                  </span>
                </td>
                <td className="px-4 py-3 text-right hidden sm:table-cell">
                  <span className="text-gray-300 font-mono">{formatVolume(m.volume_24h)}</span>
                </td>
                <td className="px-4 py-3 hidden lg:table-cell">
                  <div className="flex gap-1 flex-wrap">
                    {(m.linked_tickers || []).slice(0, 3).map((t) => (
                      <span key={t} className="text-xs bg-gray-800 text-gray-300 px-1.5 py-0.5 rounded font-mono">
                        {t}
                      </span>
                    ))}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
