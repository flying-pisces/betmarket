"use client";
import Link from "next/link";
import { billingApi } from "@/lib/api";

const tiers = [
  {
    name: "Free",
    price: "$0",
    period: "forever",
    description: "Get a taste of prediction market intelligence.",
    cta: "Get started free",
    href: "/auth/register",
    highlight: false,
    features: [
      "3 signals per day",
      "Top 10 markets by volume",
      "Volume spike alerts only",
      "Delayed data (15 min)",
      "No financial correlations",
    ],
    missing: ["Financial impact layer", "Real-time data", "Email alerts", "API access"],
  },
  {
    name: "Pro",
    price: "$39",
    period: "/month",
    description: "For active traders who need the full signal layer.",
    cta: "Start Pro",
    tier: "pro" as const,
    highlight: true,
    features: [
      "20 signals per day",
      "All markets (200+ active)",
      "All signal types incl. Fed Policy",
      "Real-time data",
      "Financial impact per signal",
      "Email alerts",
      "50 alert subscriptions",
    ],
    missing: ["Webhook delivery", "API access", "Historical data"],
  },
  {
    name: "Institutional",
    price: "$299",
    period: "/month",
    description: "For funds, desks, and teams needing full data access.",
    cta: "Start Institutional",
    tier: "institutional" as const,
    highlight: false,
    features: [
      "Unlimited signals",
      "All markets, all platforms",
      "Webhook & API delivery",
      "Full historical data",
      "Custom correlation queries",
      "Priority support",
      "White-label data feed (add-on)",
    ],
    missing: [],
  },
];

export default function PricingPage() {
  async function handleCheckout(tier: "pro" | "institutional") {
    try {
      const resp = await billingApi.checkout(tier);
      window.location.href = resp.data.checkout_url;
    } catch {
      // Not logged in — redirect to register
      window.location.href = `/auth/register?next=/pricing`;
    }
  }

  return (
    <main className="min-h-screen bg-gray-950 text-white">
      <nav className="border-b border-gray-800 px-6 py-4 flex items-center justify-between">
        <Link href="/" className="text-xl font-bold tracking-tight">BetMarket</Link>
        <Link href="/auth/login" className="text-sm text-gray-400 hover:text-white">Sign in</Link>
      </nav>

      <div className="max-w-5xl mx-auto px-6 pt-20 pb-32">
        <div className="text-center mb-14">
          <h1 className="text-4xl font-bold mb-4">Simple, transparent pricing</h1>
          <p className="text-gray-400 text-lg">
            Start free. Upgrade when the signals start paying for themselves.
          </p>
        </div>

        <div className="grid md:grid-cols-3 gap-6">
          {tiers.map((tier) => (
            <div
              key={tier.name}
              className={`rounded-2xl border p-8 flex flex-col gap-6 ${
                tier.highlight
                  ? "border-indigo-500 bg-indigo-950/30"
                  : "border-gray-800 bg-gray-900/30"
              }`}
            >
              {tier.highlight && (
                <div className="text-xs font-semibold text-indigo-300 uppercase tracking-wider">
                  Most popular
                </div>
              )}
              <div>
                <h2 className="text-2xl font-bold">{tier.name}</h2>
                <div className="mt-2 flex items-baseline gap-1">
                  <span className="text-4xl font-bold">{tier.price}</span>
                  <span className="text-gray-400 text-sm">{tier.period}</span>
                </div>
                <p className="text-gray-400 text-sm mt-2">{tier.description}</p>
              </div>

              <ul className="space-y-2.5 flex-1">
                {tier.features.map((f) => (
                  <li key={f} className="flex gap-2 text-sm text-gray-300">
                    <span className="text-emerald-400 mt-0.5">✓</span>
                    {f}
                  </li>
                ))}
                {tier.missing.map((f) => (
                  <li key={f} className="flex gap-2 text-sm text-gray-600">
                    <span className="mt-0.5">✗</span>
                    {f}
                  </li>
                ))}
              </ul>

              {tier.href ? (
                <Link
                  href={tier.href}
                  className="block text-center py-3 rounded-xl font-semibold border border-gray-700 hover:border-gray-500 text-gray-300 transition-colors text-sm"
                >
                  {tier.cta}
                </Link>
              ) : (
                <button
                  onClick={() => tier.tier && handleCheckout(tier.tier)}
                  className={`py-3 rounded-xl font-semibold text-sm transition-colors ${
                    tier.highlight
                      ? "bg-indigo-600 hover:bg-indigo-500 text-white"
                      : "border border-gray-700 hover:border-gray-500 text-gray-300"
                  }`}
                >
                  {tier.cta}
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </main>
  );
}
