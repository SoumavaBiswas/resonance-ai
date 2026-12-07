import React, { useState } from "react";
import {
  Bot,
  CheckCircle2,
  MessageSquare,
  Play,
  Send,
  Sparkles,
  User,
  XCircle,
} from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import type { CallDetail } from "../types";

interface Props {
  onCallUpdated: () => void;
}

export const SimulatorPage: React.FC<Props> = ({ onCallUpdated }) => {
  const [guestName, setGuestName] = useState("Kavya Reddy");
  const [phoneNumber, setPhoneNumber] = useState(
    `+9198${Math.floor(10000000 + Math.random() * 89999999)}`
  );
  const [hotelName, setHotelName] = useState("Treebo Trend Lotus Suites");
  const [reviewUrl, setReviewUrl] = useState("https://g.page/r/example-hotel/review");
  const [mode, setMode] = useState<"auto" | "interactive">("auto");
  const [scenario, setScenario] = useState("positive");

  const [activeCall, setActiveCall] = useState<CallDetail | null>(null);
  const [guestInput, setGuestInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleStartSimulation = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const selectedScenario = mode === "interactive" ? "interactive" : scenario;
      const created = await api.createCall({
        guest_name: guestName.trim() || "Demo Guest",
        phone_number: phoneNumber.trim(),
        hotel_name: hotelName.trim() || undefined,
        review_url: reviewUrl.trim() || undefined,
        consent_given: true,
        whatsapp_consent: true,
        is_simulated: true,
        simulation_scenario: selectedScenario,
      });

      if (mode === "interactive") {
        // Start with initial AI greeting turn
        await api.simulateTurn(created.id, "");
        const refreshed = await api.getCall(created.id);
        setActiveCall(refreshed);
      } else {
        const completed = await api.runSimulatedScenario(created.id);
        setActiveCall(completed);
      }
      // Generate fresh phone for next simulation so duplicate active-call guard doesn't trip
      setPhoneNumber(`+9198${Math.floor(10000000 + Math.random() * 89999999)}`);
      onCallUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run simulation");
    } finally {
      setLoading(false);
    }
  };

  const handleSendTurn = async (textOverride?: string) => {
    if (!activeCall) return;
    const text = (textOverride ?? guestInput).trim();
    if (!text) return;
    setError(null);
    setLoading(true);
    try {
      await api.simulateTurn(activeCall.id, text);
      const updated = await api.getCall(activeCall.id);
      setActiveCall(updated);
      if (!textOverride) setGuestInput("");
      onCallUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to process turn");
    } finally {
      setLoading(false);
    }
  };

  const isInteractiveInProgress =
    activeCall &&
    activeCall.simulation_scenario === "interactive" &&
    ["IN_PROGRESS", "CREATED", "RINGING", "INITIATING"].includes(activeCall.status);

  const latestWa =
    activeCall && activeCall.whatsapp_messages.length > 0
      ? activeCall.whatsapp_messages[activeCall.whatsapp_messages.length - 1]
      : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
            <Sparkles className="w-6 h-6 text-indigo-600" /> Interactive Demo Simulator
          </h1>
          <p className="text-sm text-slate-500">
            Test the full AI Voice Feedback pipeline safely in Mock Mode without real telephony or
            WhatsApp charges.
          </p>
        </div>
        <span className="px-3 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 border border-amber-200 self-start">
          SIMULATED SANDBOX
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Control Panel */}
        <form
          onSubmit={handleStartSimulation}
          className="lg:col-span-4 bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4 self-start"
        >
          <h2 className="text-base font-semibold text-slate-900">1. Configure Demo Guest</h2>

          {error && (
            <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700">
              {error}
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Guest Name</label>
            <input
              type="text"
              required
              value={guestName}
              onChange={(e) => setGuestName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Phone Number</label>
            <input
              type="tel"
              required
              value={phoneNumber}
              onChange={(e) => setPhoneNumber(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Hotel / Property</label>
            <input
              type="text"
              value={hotelName}
              onChange={(e) => setHotelName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Review URL</label>
            <input
              type="url"
              value={reviewUrl}
              onChange={(e) => setReviewUrl(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="pt-2 border-t border-slate-100 space-y-2">
            <label className="block text-xs font-medium text-slate-600">Simulation Mode</label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setMode("auto")}
                className={`py-2 px-3 rounded-lg text-xs font-semibold border ${
                  mode === "auto"
                    ? "bg-indigo-50 border-indigo-500 text-indigo-700"
                    : "border-slate-200 text-slate-600"
                }`}
              >
                Auto Scenario
              </button>
              <button
                type="button"
                onClick={() => setMode("interactive")}
                className={`py-2 px-3 rounded-lg text-xs font-semibold border ${
                  mode === "interactive"
                    ? "bg-indigo-50 border-indigo-500 text-indigo-700"
                    : "border-slate-200 text-slate-600"
                }`}
              >
                Live Turn-by-Turn
              </button>
            </div>
          </div>

          {mode === "auto" && (
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Conversation Scenario
              </label>
              <select
                value={scenario}
                onChange={(e) => setScenario(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="positive">Scenario 1: Positive Experience</option>
                <option value="negative">Scenario 2: Negative Experience</option>
                <option value="mixed">Scenario 3: Mixed Experience</option>
                <option value="busy">Scenario 4: Guest Is Busy</option>
                <option value="no_answer">Scenario 5: No Answer</option>
              </select>
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-60 flex items-center justify-center gap-2 shadow-sm"
          >
            <Play className="w-4 h-4" />
            {loading
              ? "Running Simulation..."
              : mode === "interactive"
              ? "Start Interactive Call"
              : "Start Simulated Call"}
          </button>
        </form>

        {/* Right Live Transcript & Results */}
        <div className="lg:col-span-8 space-y-5">
          {/* Conversation Window */}
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <h2 className="text-base font-semibold text-slate-900">
                  2. Live Conversation &amp; Transcript
                </h2>
                {activeCall && <StatusBadge value={activeCall.status} />}
              </div>
              {activeCall?.session && (
                <span className="text-xs font-mono px-2.5 py-1 rounded bg-slate-100 text-slate-700">
                  FSM State: {activeCall.session.state}
                </span>
              )}
            </div>

            <div className="py-4 space-y-3 min-h-[240px] max-h-[380px] overflow-y-auto">
              {!activeCall ? (
                <div className="h-48 flex flex-col items-center justify-center text-slate-400 text-sm">
                  <Bot className="w-8 h-8 mb-2 text-slate-300" />
                  Select a scenario and click "Start Simulated Call" to watch the AI agent.
                </div>
              ) : !activeCall.session || activeCall.session.messages.length === 0 ? (
                <div className="h-40 flex items-center justify-center text-slate-400 text-sm">
                  Call ended ({activeCall.status}): {activeCall.failure_reason || "No transcript."}
                </div>
              ) : (
                activeCall.session.messages.map((m) => {
                  const isAi = m.speaker === "ai";
                  return (
                    <div
                      key={m.id}
                      className={`flex gap-2.5 ${isAi ? "items-start" : "items-start flex-row-reverse"}`}
                    >
                      <div
                        className={`p-2 rounded-full shrink-0 ${
                          isAi ? "bg-indigo-100 text-indigo-700" : "bg-slate-200 text-slate-700"
                        }`}
                      >
                        {isAi ? <Bot className="w-4 h-4" /> : <User className="w-4 h-4" />}
                      </div>
                      <div
                        className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-sm ${
                          isAi
                            ? "bg-indigo-50 text-slate-900 rounded-tl-none"
                            : "bg-slate-100 text-slate-900 rounded-tr-none"
                        }`}
                      >
                        <div className="text-[10px] font-semibold uppercase text-slate-500 mb-0.5">
                          {isAi ? "AI Agent" : activeCall.guest_name} • {m.state_at_turn}
                        </div>
                        {m.content}
                      </div>
                    </div>
                  );
                })
              )}
            </div>

            {isInteractiveInProgress && (
              <div className="pt-3 border-t border-slate-100 space-y-2">
                <div className="flex flex-wrap gap-1.5">
                  {[
                    "Yes, speaking.",
                    "Yes, go ahead.",
                    "The stay was excellent and staff were very helpful!",
                    "The room wasn't clean and the AC wasn't working.",
                    "No, that's everything. Thank you!",
                  ].map((chip) => (
                    <button
                      key={chip}
                      type="button"
                      onClick={() => handleSendTurn(chip)}
                      className="text-xs px-2.5 py-1 rounded-full bg-slate-100 hover:bg-indigo-50 hover:text-indigo-700 text-slate-700 transition-colors"
                    >
                      {chip}
                    </button>
                  ))}
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={guestInput}
                    onChange={(e) => setGuestInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        handleSendTurn();
                      }
                    }}
                    placeholder="Type guest response..."
                    className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  <button
                    type="button"
                    disabled={loading || !guestInput.trim()}
                    onClick={() => handleSendTurn()}
                    className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 disabled:opacity-50 flex items-center gap-1.5"
                  >
                    <Send className="w-4 h-4" /> Send
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Extracted Feedback + WhatsApp */}
          {activeCall?.feedback && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
                <h3 className="text-sm font-semibold text-slate-900">3. Extracted Feedback</h3>
                <div className="flex items-center gap-3">
                  <StatusBadge value={activeCall.feedback.overall_sentiment} />
                  <span className="text-lg font-bold text-slate-900">
                    {activeCall.feedback.satisfaction_score} / 5
                  </span>
                </div>
                <p className="text-sm text-slate-700">{activeCall.feedback.summary}</p>
                {activeCall.feedback.complaints.length > 0 && (
                  <div className="text-xs text-rose-700 bg-rose-50 p-2.5 rounded-lg">
                    <strong>Complaints:</strong> {activeCall.feedback.complaints.join("; ")}
                  </div>
                )}
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
                <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-1.5">
                  <MessageSquare className="w-4 h-4 text-emerald-600" /> 4. WhatsApp Trigger Result
                </h3>
                <div className="flex items-start gap-2">
                  {activeCall.feedback.review_eligible ? (
                    <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
                  ) : (
                    <XCircle className="w-5 h-5 text-rose-500 shrink-0" />
                  )}
                  <div className="text-sm">
                    <div className="font-semibold">
                      {activeCall.feedback.review_eligible
                        ? "WhatsApp Review Link Triggered"
                        : "WhatsApp Review Link Suppressed"}
                    </div>
                    <div className="text-xs text-slate-500">
                      {activeCall.feedback.eligibility_reason}
                    </div>
                  </div>
                </div>
                {latestWa && (
                  <div className="p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 space-y-1">
                    <div className="flex justify-between font-semibold">
                      <span>Status: {latestWa.status}</span>
                      <span className="font-mono">{latestWa.gupshup_message_id}</span>
                    </div>
                    <p>{latestWa.message_content}</p>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
