import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  Ban,
  Bot,
  CheckCircle2,
  MessageSquare,
  Phone,
  RefreshCw,
  ShieldAlert,
  User,
  XCircle,
} from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import type { CallDetail } from "../types";

export const CallDetailPage: React.FC = () => {
  const { callId } = useParams<{ callId: string }>();
  const navigate = useNavigate();
  const [call, setCall] = useState<CallDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadCall = async () => {
    if (!callId) return;
    setLoading(true);
    try {
      const data = await api.getCall(callId);
      setCall(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load call");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCall();
  }, [callId]);

  const handleRetry = async () => {
    if (!call) return;
    setActionMsg(null);
    setError(null);
    try {
      const updated = await api.retryCall(call.id);
      setCall(updated);
      setActionMsg("Call retry queued successfully.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Retry failed");
    }
  };

  const handleCancel = async () => {
    if (!call) return;
    setActionMsg(null);
    setError(null);
    try {
      const updated = await api.cancelCall(call.id);
      setCall(updated);
      setActionMsg("Call cancelled.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Cancel failed");
    }
  };

  const handleMarkDnc = async () => {
    if (!call) return;
    try {
      await api.toggleDoNotCall(call.guest_id, true);
      setActionMsg("Guest marked as Do-Not-Call for future outreach.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update DNC");
    }
  };

  if (loading && !call) {
    return <div className="py-12 text-center text-slate-500">Loading call details...</div>;
  }

  if (!call) {
    return (
      <div className="py-12 text-center space-y-3">
        <p className="text-rose-600">{error || "Call not found"}</p>
        <button
          type="button"
          onClick={() => navigate("/calls")}
          className="text-sm text-indigo-600 underline"
        >
          Back to Call History
        </button>
      </div>
    );
  }

  const canRetry = ["FAILED", "BUSY", "NO_ANSWER", "CANCELLED"].includes(call.status);
  const canCancel = ["CREATED", "SCHEDULED", "INITIATING", "RINGING", "IN_PROGRESS"].includes(
    call.status
  );
  const wa = call.whatsapp_messages[call.whatsapp_messages.length - 1];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="p-2 rounded-lg border border-slate-200 bg-white hover:bg-slate-50"
          >
            <ArrowLeft className="w-4 h-4 text-slate-600" />
          </button>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-xl font-bold text-slate-900">{call.guest_name}</h1>
              <StatusBadge value={call.status} />
              <span
                className={`text-xs px-2 py-0.5 rounded-full font-semibold ${
                  call.is_simulated
                    ? "bg-amber-100 text-amber-800"
                    : "bg-emerald-100 text-emerald-800"
                }`}
              >
                {call.is_simulated ? "Simulated Demo Call" : "Live Telephony Call"}
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Call ID: <span className="font-mono">{call.id}</span>
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={loadCall}
            className="px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50 flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          {canRetry && (
            <button
              type="button"
              onClick={handleRetry}
              className="px-3 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
            >
              Retry Call
            </button>
          )}
          {canCancel && (
            <button
              type="button"
              onClick={handleCancel}
              className="px-3 py-2 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700"
            >
              Cancel Call
            </button>
          )}
          <button
            type="button"
            onClick={handleMarkDnc}
            className="px-3 py-2 rounded-lg border border-rose-200 bg-rose-50 text-rose-700 text-xs font-medium hover:bg-rose-100 flex items-center gap-1"
          >
            <Ban className="w-3.5 h-3.5" /> Mark DNC
          </button>
        </div>
      </div>

      {actionMsg && (
        <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-sm text-emerald-800">
          {actionMsg}
        </div>
      )}
      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-sm text-rose-800">
          {error}
        </div>
      )}

      {/* Top Info Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <User className="w-4 h-4 text-indigo-600" /> Guest Information
          </h2>
          <dl className="grid grid-cols-2 gap-y-2 text-sm">
            <dt className="text-slate-500">Guest Name</dt>
            <dd className="font-medium text-slate-900">{call.guest_name}</dd>
            <dt className="text-slate-500">Phone Number</dt>
            <dd className="font-mono text-slate-800">{call.phone_number}</dd>
            <dt className="text-slate-500">Hotel / Property</dt>
            <dd className="text-slate-800">{call.hotel_name || "—"}</dd>
            <dt className="text-slate-500">Language</dt>
            <dd className="text-slate-800 uppercase">{call.preferred_language}</dd>
            <dt className="text-slate-500">Call Date &amp; Time</dt>
            <dd className="text-slate-800">{new Date(call.created_at).toLocaleString()}</dd>
          </dl>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <Phone className="w-4 h-4 text-indigo-600" /> Call Information
          </h2>
          <dl className="grid grid-cols-2 gap-y-2 text-sm">
            <dt className="text-slate-500">Provider</dt>
            <dd className="uppercase font-medium text-slate-900">{call.telephony_provider}</dd>
            <dt className="text-slate-500">Exotel Call SID</dt>
            <dd className="font-mono text-xs text-slate-700">{call.exotel_call_sid || "—"}</dd>
            <dt className="text-slate-500">Duration</dt>
            <dd className="text-slate-800">
              {call.duration_seconds !== null ? `${call.duration_seconds} seconds` : "—"}
            </dd>
            <dt className="text-slate-500">Retries Used</dt>
            <dd className="text-slate-800">
              {call.retry_count} / {call.max_retries}
            </dd>
            <dt className="text-slate-500">Recording Ref</dt>
            <dd className="font-mono text-xs text-slate-600 truncate">
              {call.recording_url || "—"}
            </dd>
          </dl>
        </div>
      </div>

      {/* Transcript + AI Analysis */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Transcript */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-slate-900">Conversation Transcript</h2>
            {call.session && (
              <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-600">
                State: {call.session.state}
              </span>
            )}
          </div>

          <div className="space-y-3 max-h-[460px] overflow-y-auto pr-1">
            {!call.session || call.session.messages.length === 0 ? (
              <div className="py-10 text-center text-sm text-slate-400">
                No conversation turns recorded for this call.
              </div>
            ) : (
              call.session.messages.map((msg) => {
                const isAi = msg.speaker === "ai";
                return (
                  <div
                    key={msg.id}
                    className={`flex gap-3 ${isAi ? "items-start" : "items-start flex-row-reverse"}`}
                  >
                    <div
                      className={`p-2 rounded-full shrink-0 ${
                        isAi ? "bg-indigo-100 text-indigo-700" : "bg-slate-200 text-slate-700"
                      }`}
                    >
                      {isAi ? <Bot className="w-4 h-4" /> : <User className="w-4 h-4" />}
                    </div>
                    <div
                      className={`max-w-[82%] rounded-2xl px-4 py-2.5 text-sm ${
                        isAi
                          ? "bg-indigo-50 text-slate-900 rounded-tl-none"
                          : "bg-slate-100 text-slate-900 rounded-tr-none"
                      }`}
                    >
                      <div className="flex items-center gap-2 text-[11px] text-slate-500 mb-1">
                        <span className="font-semibold uppercase">
                          {isAi ? "AI Agent" : call.guest_name}
                        </span>
                        <span>• {msg.state_at_turn}</span>
                        <span>• {new Date(msg.timestamp).toLocaleTimeString()}</span>
                      </div>
                      <p>{msg.content}</p>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* AI Analysis & WhatsApp */}
        <div className="space-y-5">
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
            <h2 className="text-base font-semibold text-slate-900">AI Feedback Analysis</h2>

            {!call.feedback ? (
              <div className="py-6 text-center text-sm text-slate-400">
                No structured feedback extracted yet.
              </div>
            ) : (
              <>
                <div className="flex flex-wrap items-center gap-4">
                  <div>
                    <div className="text-xs text-slate-500 mb-1">Overall Sentiment</div>
                    <StatusBadge value={call.feedback.overall_sentiment} />
                  </div>
                  <div>
                    <div className="text-xs text-slate-500 mb-1">Satisfaction Score</div>
                    <div className="text-xl font-bold text-slate-900">
                      {call.feedback.satisfaction_score} / 5
                    </div>
                  </div>
                  {call.feedback.confidence !== null && (
                    <div>
                      <div className="text-xs text-slate-500 mb-1">Confidence</div>
                      <div className="text-sm font-semibold text-slate-700">
                        {Math.round(call.feedback.confidence * 100)}%
                      </div>
                    </div>
                  )}
                </div>

                <div>
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1">
                    Summary
                  </div>
                  <p className="text-sm text-slate-800 bg-slate-50 p-3 rounded-lg border border-slate-100">
                    {call.feedback.summary}
                  </p>
                </div>

                {Object.keys(call.feedback.categories).length > 0 && (
                  <div>
                    <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                      Category Breakdown
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {Object.entries(call.feedback.categories).map(([cat, val]) => (
                        <div
                          key={cat}
                          className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-slate-200 bg-slate-50 text-xs"
                        >
                          <span className="capitalize font-medium text-slate-700">{cat}:</span>
                          <StatusBadge value={val} />
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {call.feedback.complaints.length > 0 && (
                  <div>
                    <div className="text-xs font-semibold uppercase tracking-wider text-rose-600 mb-1 flex items-center gap-1">
                      <AlertTriangle className="w-3.5 h-3.5" /> Complaints
                    </div>
                    <ul className="list-disc list-inside text-sm text-slate-700 space-y-1">
                      {call.feedback.complaints.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {call.feedback.suggestions.length > 0 && (
                  <div>
                    <div className="text-xs font-semibold uppercase tracking-wider text-amber-700 mb-1">
                      Suggestions
                    </div>
                    <ul className="list-disc list-inside text-sm text-slate-700 space-y-1">
                      {call.feedback.suggestions.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </>
            )}
          </div>

          {/* WhatsApp Section */}
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
              <MessageSquare className="w-4 h-4 text-emerald-600" /> WhatsApp Review Automation
            </h2>

            {call.feedback ? (
              <div className="flex items-start gap-2.5 p-3 rounded-lg bg-slate-50 border border-slate-200">
                {call.feedback.review_eligible ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                ) : (
                  <XCircle className="w-5 h-5 text-rose-500 shrink-0 mt-0.5" />
                )}
                <div className="text-sm">
                  <div className="font-semibold text-slate-900">
                    {call.feedback.review_eligible
                      ? "Eligible for Review Request"
                      : "Not Eligible for Review Request"}
                  </div>
                  <div className="text-xs text-slate-600 mt-0.5">
                    {call.feedback.eligibility_reason}
                  </div>
                </div>
              </div>
            ) : (
              <div className="text-sm text-slate-400 flex items-center gap-1.5">
                <ShieldAlert className="w-4 h-4" /> Pending conversation completion
              </div>
            )}

            {wa && (
              <div className="space-y-2 pt-2 border-t border-slate-100 text-sm">
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Delivery Status</span>
                  <StatusBadge value={wa.status} />
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Gupshup Message ID</span>
                  <span className="font-mono text-xs text-slate-700">
                    {wa.gupshup_message_id || "—"}
                  </span>
                </div>
                <div>
                  <div className="text-xs text-slate-500 mb-1">Message Content</div>
                  <p className="text-xs bg-emerald-50 text-emerald-900 p-3 rounded-lg border border-emerald-200">
                    {wa.message_content}
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
