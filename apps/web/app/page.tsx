import Link from "next/link";

export default function Home() {
  return (
    <main className="min-h-screen bg-gray-950 text-white">
      {/* Nav */}
      <nav className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <span className="text-xl font-bold tracking-tight">BetMarket</span>
        <div className="flex gap-4 items-center text-sm">
          <Link href="/pricing" className="text-gray-400 hover:text-white transition-colors">Pricing</Link>
          <Link href="/auth/login" className="text-gray-400 hover:text-white transition-colors">Sign in</Link>
          <Link
            href="/auth/register"
            className="bg-indigo-600 hover:bg-indigo-500 px-4 py-2 rounded-lg font-medium transition-colors"
          >
            Get started
          </Link>
        </div>
      </nav>

      {/* Hero */}
      <section className="max-w-5xl mx-auto px-6 pt-24 pb-16 text-center">
        <div className="inline-flex items-center gap-2 bg-indigo-900/40 border border-indigo-700/50 rounded-full px-4 py-1.5 text-sm text-indigo-300 mb-8">
          <span className="w-2 h-2 rounded-full bg-indigo-400 animate-pulse" />
          Live data from Polymarket & Kalshi
        </div>
        <h1 className="text-5xl sm:text-6xl font-bold tracking-tight mb-6 bg-gradient-to-b from-white to-gray-400 bg-clip-text text-transparent">
          Prediction market signals<br />for financial traders
        </h1>
        <p className="text-xl text-gray-400 max-w-2xl mx-auto mb-10">
          Real-time alerts when prediction markets move — with direct correlation to
          equities, bonds, and commodities. Know before the market catches up.
        </p>
        <div className="flex gap-4 justify-center flex-wrap">
          <Link
            href="/auth/register"
            className="bg-indigo-600 hover:bg-indigo-500 px-8 py-3.5 rounded-xl font-semibold text-lg transition-colors"
          >
            Start free
          </Link>
          <Link
            href="/dashboard"
            className="border border-gray-700 hover:border-gray-500 px-8 py-3.5 rounded-xl font-semibold text-lg text-gray-300 transition-colors"
          >
            View dashboard
          </Link>
        </div>
      </section>

      {/* Signal preview cards */}
      <section className="max-w-5xl mx-auto px-6 pb-20">
        <div className="grid md:grid-cols-3 gap-4">
          <SignalCard
            badge="Fed Policy"
            badgeColor="bg-purple-900/60 text-purple-300 border-purple-700/50"
            title="FOMC Rate Decision: 78% probability of Hold"
            body="Probability jumped 12pp on $2.1M volume. TLT bullish, GLD bullish, dollar softens."
            tickers={[
              { t: "TLT", dir: "bullish" },
              { t: "GLD", dir: "bullish" },
              { t: "UUP", dir: "bearish" },
            ]}
            time="4m ago"
          />
          <SignalCard
            badge="Volume Spike"
            badgeColor="bg-orange-900/60 text-orange-300 border-orange-700/50"
            title="Ukraine Ceasefire: 4.2x normal volume"
            body="24h volume of $890K is 4.2x the 7-day average. Smart money positioning ahead of resolution."
            tickers={[
              { t: "USO", dir: "watch" },
              { t: "UNG", dir: "watch" },
              { t: "LMT", dir: "watch" },
            ]}
            time="11m ago"
          />
          <SignalCard
            badge="Econ Indicator"
            badgeColor="bg-blue-900/60 text-blue-300 border-blue-700/50"
            title="CPI Above 3%: Probability drops 8pp"
            body="Market now pricing 34% chance of hot print, down from 42%. TIPS and bond positioning shifts."
            tickers={[
              { t: "TIP", dir: "bearish" },
              { t: "TLT", dir: "bullish" },
              { t: "SPY", dir: "bullish" },
            ]}
            time="23m ago"
          />
        </div>
      </section>

      {/* Feature grid */}
      <section className="border-t border-gray-800 bg-gray-900/30">
        <div className="max-w-5xl mx-auto px-6 py-20 grid md:grid-cols-3 gap-8">
          {[
            {
              icon: "⚡",
              title: "Real-time alerts",
              desc: "Get notified the moment high-volume prediction markets move. Email and webhook delivery.",
            },
            {
              icon: "📈",
              title: "Financial correlations",
              desc: "Every signal includes the correlated equities, bonds, and commodities — with historical impact data.",
            },
            {
              icon: "🔍",
              title: "Multi-platform coverage",
              desc: "Polymarket and Kalshi in one feed. Normalized data, unified signal engine.",
            },
          ].map((f) => (
            <div key={f.title} className="space-y-3">
              <div className="text-3xl">{f.icon}</div>
              <h3 className="text-lg font-semibold">{f.title}</h3>
              <p className="text-gray-400 text-sm leading-relaxed">{f.desc}</p>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}

function SignalCard({
  badge,
  badgeColor,
  title,
  body,
  tickers,
  time,
}: {
  badge: string;
  badgeColor: string;
  title: string;
  body: string;
  tickers: { t: string; dir: string }[];
  time: string;
}) {
  const dirColors: Record<string, string> = {
    bullish: "text-emerald-400",
    bearish: "text-red-400",
    watch: "text-yellow-400",
  };

  return (
    <div className="border border-gray-800 rounded-xl p-5 bg-gray-900/50 space-y-3">
      <div className="flex items-center justify-between">
        <span className={`text-xs font-medium px-2.5 py-1 rounded-full border ${badgeColor}`}>
          {badge}
        </span>
        <span className="text-xs text-gray-500">{time}</span>
      </div>
      <h3 className="font-semibold text-sm leading-snug">{title}</h3>
      <p className="text-xs text-gray-400 leading-relaxed">{body}</p>
      <div className="flex gap-2 flex-wrap">
        {tickers.map(({ t, dir }) => (
          <span key={t} className="text-xs font-mono bg-gray-800 px-2 py-0.5 rounded">
            <span className="text-gray-400">{t}</span>{" "}
            <span className={dirColors[dir] || "text-gray-400"}>{dir}</span>
          </span>
        ))}
      </div>
    </div>
  );
}
