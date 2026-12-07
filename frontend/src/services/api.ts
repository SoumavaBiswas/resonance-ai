import type {
  AnalyticsOverview,
  CallDetail,
  CallTrendPoint,
  CreateCallPayload,
  IntegrationsConfig,
  LLMConfig,
  PaginatedCalls,
  SentimentDistributionItem,
  SimulateTurnResponse,
  UserProfile,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";
const TOKEN_KEY = "ai_feedback_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const resp = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });

  if (resp.status === 401 && path !== "/auth/demo-session" && path !== "/auth/login") {
    // Attempt seamless demo session bootstrap if enabled on backend
    const demoResp = await fetch(`${API_BASE}/auth/demo-session`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
    });
    if (demoResp.ok) {
      const demoData = await demoResp.json();
      setStoredToken(demoData.access_token);
      headers["Authorization"] = `Bearer ${demoData.access_token}`;
      const retry = await fetch(`${API_BASE}${path}`, { ...init, headers });
      if (retry.ok) {
        return retry.json() as Promise<T>;
      }
    }
  }

  if (!resp.ok) {
    let errMsg = `Request failed (${resp.status})`;
    try {
      const errJson = await resp.json();
      errMsg = errJson?.error?.message || errJson?.detail || errMsg;
    } catch {
      // ignore parse failure
    }
    throw new Error(errMsg);
  }

  return resp.json() as Promise<T>;
}

export const api = {
  async ensureSession(): Promise<UserProfile | null> {
    if (!getStoredToken()) {
      try {
        const res = await request<{ access_token: string; user: UserProfile }>(
          "/auth/demo-session",
          { method: "POST" }
        );
        setStoredToken(res.access_token);
        return res.user;
      } catch {
        return null;
      }
    }
    try {
      return await request<UserProfile>("/auth/me");
    } catch {
      setStoredToken(null);
      return null;
    }
  },

  async login(email: string, password: string): Promise<UserProfile> {
    const res = await request<{ access_token: string; user: UserProfile }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoredToken(res.access_token);
    return res.user;
  },

  getCalls(params: Record<string, string | number | boolean | undefined> = {}): Promise<PaginatedCalls> {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") {
        qs.set(k, String(v));
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<PaginatedCalls>(`/calls${suffix}`);
  },

  getCall(callId: string): Promise<CallDetail> {
    return request<CallDetail>(`/calls/${callId}`);
  },

  createCall(payload: CreateCallPayload): Promise<CallDetail> {
    return request<CallDetail>("/calls", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  retryCall(callId: string): Promise<CallDetail> {
    return request<CallDetail>(`/calls/${callId}/retry`, { method: "POST" });
  },

  cancelCall(callId: string): Promise<CallDetail> {
    return request<CallDetail>(`/calls/${callId}/cancel`, { method: "POST" });
  },

  runSimulatedScenario(callId: string): Promise<CallDetail> {
    return request<CallDetail>(`/calls/${callId}/simulate/run`, { method: "POST" });
  },

  simulateTurn(callId: string, guestUtterance: string): Promise<SimulateTurnResponse> {
    return request<SimulateTurnResponse>(`/calls/${callId}/simulate/turn`, {
      method: "POST",
      body: JSON.stringify({ guest_utterance: guestUtterance }),
    });
  },

  toggleDoNotCall(guestId: string, doNotCall: boolean): Promise<{ guest_id: string; do_not_call: boolean }> {
    return request(`/guests/${guestId}/do-not-call`, {
      method: "POST",
      body: JSON.stringify({ do_not_call: doNotCall }),
    });
  },

  getAnalyticsOverview(): Promise<AnalyticsOverview> {
    return request<AnalyticsOverview>("/analytics/overview");
  },

  getSentimentDistribution(): Promise<SentimentDistributionItem[]> {
    return request<SentimentDistributionItem[]>("/analytics/sentiment");
  },

  getCallTrends(): Promise<CallTrendPoint[]> {
    return request<CallTrendPoint[]>("/analytics/call-trends");
  },

  getLLMConfig(): Promise<LLMConfig> {
    return request<LLMConfig>("/config/llm");
  },

  updateLLMConfig(payload: {
    provider: LLMConfig["provider"];
    openai?: LLMConfig["openai"];
    gemini?: LLMConfig["gemini"];
    mistral?: LLMConfig["mistral"];
  }): Promise<LLMConfig> {
    return request<LLMConfig>("/config/llm", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  getIntegrationsConfig(): Promise<IntegrationsConfig> {
    return request<IntegrationsConfig>("/config/integrations");
  },

  updateIntegrationsConfig(payload: Partial<IntegrationsConfig>): Promise<IntegrationsConfig> {
    return request<IntegrationsConfig>("/config/integrations", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },
};
