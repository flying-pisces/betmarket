import axios from "axios";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export const api = axios.create({
  baseURL: API_BASE,
  headers: { "Content-Type": "application/json" },
});

// Attach token from localStorage on each request
api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("token");
    if (token) config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Types
export interface Market {
  id: string;
  platform: string;
  title: string;
  category: string;
  yes_price: number | null;
  no_price: number | null;
  volume_24h: number | null;
  liquidity: number | null;
  trader_count: number | null;
  closes_at: string | null;
  linked_tickers: string[] | null;
  correlated_assets: Record<string, number> | null;
  is_featured: boolean;
  last_synced_at: string;
}

export interface Signal {
  id: string;
  market_id: string;
  signal_type: string;
  title: string;
  body: string;
  financial_impact: Array<{
    ticker: string;
    direction: string;
    rationale?: string;
  }> | null;
  confidence_score: number | null;
  magnitude: number | null;
  yes_price_at_signal: number | null;
  volume_24h_at_signal: number | null;
  created_at: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  tier: "free" | "pro" | "institutional";
  is_verified: boolean;
  alerts_used_this_month: number;
  alerts_limit: number;
  signals_viewed_today: number;
  signals_daily_limit: number;
}

// Auth
export const authApi = {
  register: (data: { email: string; password: string; full_name: string }) =>
    api.post<{ access_token: string }>("/auth/register", data),
  login: (data: { email: string; password: string }) =>
    api.post<{ access_token: string }>("/auth/login", data),
  me: () => api.get<User>("/auth/me"),
};

// Markets
export const marketsApi = {
  list: (params?: { platform?: string; category?: string; min_volume?: number; limit?: number }) =>
    api.get<Market[]>("/markets", { params }),
  get: (id: string) => api.get<Market>(`/markets/${id}`),
  signals: (id: string) => api.get<Signal[]>(`/markets/${id}/signals`),
};

// Signals
export const signalsApi = {
  list: (params?: { signal_type?: string; limit?: number }) =>
    api.get<Signal[]>("/signals", { params }),
  fedPolicy: () => api.get<Signal[]>("/signals/fed-policy"),
};

// Billing
export const billingApi = {
  checkout: (tier: "pro" | "institutional") =>
    api.post<{ checkout_url: string }>("/billing/checkout", null, { params: { tier } }),
  portal: () => api.post<{ portal_url: string }>("/billing/portal"),
};
