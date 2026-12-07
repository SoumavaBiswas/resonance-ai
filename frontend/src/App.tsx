import React, { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { CheckCircle2, X } from "lucide-react";
import { AddGuestCallModal } from "./components/AddGuestCallModal";
import { AppLayout } from "./layouts/AppLayout";
import { CallDetailPage } from "./pages/CallDetailPage";
import { CallHistoryPage } from "./pages/CallHistoryPage";
import { ConfigPage } from "./pages/ConfigPage";
import { DashboardPage } from "./pages/DashboardPage";
import { SimulatorPage } from "./pages/SimulatorPage";
import { api } from "./services/api";
import type {
  AnalyticsOverview,
  CallDetail,
  CallSummary,
  CallTrendPoint,
  IntegrationsConfig,
  LLMConfig,
  SentimentDistributionItem,
  UserProfile,
} from "./types";

export const AppContent: React.FC = () => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [llmConfig, setLlmConfig] = useState<LLMConfig | null>(null);
  const [integrationsConfig, setIntegrationsConfig] = useState<IntegrationsConfig | null>(null);
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [sentiment, setSentiment] = useState<SentimentDistributionItem[]>([]);
  const [trends, setTrends] = useState<CallTrendPoint[]>([]);
  const [recentCalls, setRecentCalls] = useState<CallSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    try {
      const profile = await api.ensureSession();
      setUser(profile);
      const [ov, sent, tr, callsRes, lCfg, iCfg] = await Promise.all([
        api.getAnalyticsOverview(),
        api.getSentimentDistribution(),
        api.getCallTrends(),
        api.getCalls({ page: 1, page_size: 10 }),
        api.getLLMConfig(),
        api.getIntegrationsConfig(),
      ]);
      setOverview(ov);
      setSentiment(sent);
      setTrends(tr);
      setRecentCalls(callsRes.items);
      setLlmConfig(lCfg);
      setIntegrationsConfig(iCfg);
    } catch {
      // handled in UI components
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const handleCallCreated = (created: CallDetail) => {
    setToast(
      `Call initiated for ${created.guest_name} (${created.status}). Refreshing dashboard...`
    );
    loadDashboard();
    // Poll once after 2s so async worker completion reflects automatically
    setTimeout(() => {
      loadDashboard();
    }, 2000);
  };

  return (
    <AppLayout
      llmConfig={llmConfig}
      integrationsConfig={integrationsConfig}
      user={user}
      onOpenNewCall={() => setModalOpen(true)}
    >
      {toast && (
        <div className="mb-4 p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-sm flex items-center justify-between shadow-sm">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            <span>{toast}</span>
          </div>
          <button type="button" onClick={() => setToast(null)}>
            <X className="w-4 h-4 text-emerald-700" />
          </button>
        </div>
      )}

      <Routes>
        <Route
          path="/"
          element={
            <DashboardPage
              overview={overview}
              sentiment={sentiment}
              trends={trends}
              recentCalls={recentCalls}
              loading={loading}
              onOpenNewCall={() => setModalOpen(true)}
            />
          }
        />
        <Route path="/calls" element={<CallHistoryPage />} />
        <Route path="/calls/:callId" element={<CallDetailPage />} />
        <Route path="/simulator" element={<SimulatorPage onCallUpdated={loadDashboard} />} />
        <Route path="/config" element={<ConfigPage onConfigSaved={loadDashboard} />} />
      </Routes>

      <AddGuestCallModal
        isOpen={modalOpen}
        demoMode={integrationsConfig?.demo_mode ?? true}
        defaultReviewUrl={integrationsConfig?.default_review_url}
        onClose={() => setModalOpen(false)}
        onCreated={handleCallCreated}
      />
    </AppLayout>
  );
};

export function App() {
  return (
    <BrowserRouter>
      <AppContent />
    </BrowserRouter>
  );
}

export default App;
