import React from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  CheckCircle2,
  Clock,
  MessageSquare,
  PhoneCall,
  PhoneOff,
  Star,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { StatusBadge } from "../components/StatusBadge";
import type {
  AnalyticsOverview,
  CallSummary,
  CallTrendPoint,
  SentimentDistributionItem,
} from "../types";

interface Props {
  overview: AnalyticsOverview | null;
  sentiment: SentimentDistributionItem[];
  trends: CallTrendPoint[];
  recentCalls: CallSummary[];
  loading: boolean;
  onOpenNewCall: () => void;
}

const SENTIMENT_COLORS: Record<string, string> = {
  positive: "#10b981",
  mixed: "#f59e0b",
  neutral: "#64748b",
  negative: "#f43f5e",
};

export const DashboardPage: React.FC<Props> = ({
  overview,
  sentiment,
  trends,
  recentCalls,
  loading,
  onOpenNewCall,
}) => {
  const navigate = useNavigate();

  const kpis = [
    {
      label: "Total Calls",
      value: overview?.total_calls ?? 0,
      icon: PhoneCall,
      color: "text-indigo-600 bg-indigo-50",
    },
    {
      label: "Completed Calls",
      value: overview?.completed_calls ?? 0,
      icon: CheckCircle2,
      color: "text-emerald-600 bg-emerald-50",
    },
    {
      label: "In Progress",
      value: overview?.in_progress_calls ?? 0,
      icon: Activity,
      color: "text-blue-600 bg-blue-50",
    },
    {
      label: "Failed / No Answer",
      value: overview?.failed_calls ?? 0,
      icon: PhoneOff,
      color: "text-rose-600 bg-rose-50",
    },
    {
      label: "Positive Feedback",
      value: overview?.positive_feedback ?? 0,
      icon: ThumbsUp,
      color: "text-emerald-600 bg-emerald-50",
    },
    {
      label: "Negative Feedback",
      value: overview?.negative_feedback ?? 0,
      icon: ThumbsDown,
      color: "text-rose-600 bg-rose-50",
    },
    {
      label: "Avg Satisfaction",
      value: overview ? `${overview.average_satisfaction_score.toFixed(1)} / 5` : "0.0 / 5",
      icon: Star,
      color: "text-amber-600 bg-amber-50",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Hero header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Feedback Operations Dashboard</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Monitor AI outbound voice feedback calls, sentiment analysis, and WhatsApp review links.
          </p>
        </div>
        <button
          type="button"
          onClick={onOpenNewCall}
          className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 shadow-sm sm:hidden"
        >
          <PhoneCall className="w-4 h-4" />+ Add Guest &amp; Initiate Call
        </button>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3.5">
        {kpis.map(({ label, value, icon: Icon, color }) => (
          <div
            key={label}
            className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-col justify-between"
          >
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-medium text-slate-500">{label}</span>
              <div className={`p-1.5 rounded-lg ${color}`}>
                <Icon className="w-4 h-4" />
              </div>
            </div>
            <div className="text-2xl font-bold text-slate-900">{loading ? "…" : value}</div>
          </div>
        ))}
      </div>

      {/* Analytics Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Feedback & Call Trends */}
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Feedback &amp; Call Trends</h2>
              <p className="text-xs text-slate-500">Daily call volume vs positive/negative outcomes</p>
            </div>
          </div>
          <div className="h-64">
            {trends.length === 0 ? (
              <div className="h-full flex items-center justify-center text-sm text-slate-400">
                No trend data yet
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 12 }} stroke="#94a3b8" />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} stroke="#94a3b8" />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="total_calls"
                    name="Total Calls"
                    stroke="#6366f1"
                    fill="#e0e7ff"
                  />
                  <Area
                    type="monotone"
                    dataKey="positive_calls"
                    name="Positive"
                    stroke="#10b981"
                    fill="#d1fae5"
                  />
                  <Area
                    type="monotone"
                    dataKey="negative_calls"
                    name="Negative"
                    stroke="#f43f5e"
                    fill="#ffe4e6"
                  />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Sentiment Distribution & Operational Stats */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col justify-between space-y-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Sentiment Distribution</h2>
            <p className="text-xs text-slate-500">AI-classified call sentiment</p>
            <div className="h-44 mt-2">
              {sentiment.every((s) => s.count === 0) ? (
                <div className="h-full flex items-center justify-center text-sm text-slate-400">
                  No feedback recorded yet
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={sentiment.filter((s) => s.count > 0)}
                      dataKey="count"
                      nameKey="sentiment"
                      innerRadius={42}
                      outerRadius={68}
                      paddingAngle={3}
                    >
                      {sentiment
                        .filter((s) => s.count > 0)
                        .map((entry) => (
                          <Cell
                            key={entry.sentiment}
                            fill={SENTIMENT_COLORS[entry.sentiment] || "#94a3b8"}
                          />
                        ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>
            <div className="flex flex-wrap gap-3 justify-center text-xs mt-1">
              {sentiment.map((s) => (
                <div key={s.sentiment} className="flex items-center gap-1.5">
                  <span
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: SENTIMENT_COLORS[s.sentiment] || "#94a3b8" }}
                  />
                  <span className="capitalize text-slate-600">
                    {s.sentiment}: {s.count} ({s.percentage}%)
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="pt-3 border-t border-slate-100 grid grid-cols-3 gap-2 text-center">
            <div className="p-2 rounded-lg bg-slate-50">
              <div className="text-[11px] text-slate-500">Completion</div>
              <div className="text-sm font-bold text-slate-900">
                {overview?.call_completion_rate ?? 0}%
              </div>
            </div>
            <div className="p-2 rounded-lg bg-slate-50">
              <div className="text-[11px] text-slate-500 flex items-center justify-center gap-1">
                <Clock className="w-3 h-3" /> Avg Dur
              </div>
              <div className="text-sm font-bold text-slate-900">
                {overview?.average_call_duration_seconds ?? 0}s
              </div>
            </div>
            <div className="p-2 rounded-lg bg-emerald-50">
              <div className="text-[11px] text-emerald-700 flex items-center justify-center gap-1">
                <MessageSquare className="w-3 h-3" /> WA Rate
              </div>
              <div className="text-sm font-bold text-emerald-800">
                {overview?.whatsapp_delivery_rate ?? 0}%
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Recent Activity Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Recent Call Activity</h2>
            <p className="text-xs text-slate-500">Click any call to view full transcript &amp; AI feedback</p>
          </div>
          <button
            type="button"
            onClick={() => navigate("/calls")}
            className="text-xs font-semibold text-indigo-600 hover:text-indigo-700"
          >
            View All History →
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                <th className="py-3 px-4">Guest</th>
                <th className="py-3 px-4">Phone</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4">Duration</th>
                <th className="py-3 px-4">Sentiment</th>
                <th className="py-3 px-4">Score</th>
                <th className="py-3 px-4">WhatsApp</th>
                <th className="py-3 px-4">Date &amp; Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {recentCalls.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-10 text-center text-slate-400">
                    No calls recorded yet. Click "+ Add Guest &amp; Initiate Call" to start.
                  </td>
                </tr>
              ) : (
                recentCalls.map((call) => (
                  <tr
                    key={call.id}
                    onClick={() => navigate(`/calls/${call.id}`)}
                    className="hover:bg-slate-50 cursor-pointer transition-colors"
                  >
                    <td className="py-3 px-4">
                      <div className="font-medium text-slate-900 flex items-center gap-2">
                        {call.guest_name}
                        <span
                          className={`text-[10px] px-1.5 py-0.5 rounded font-semibold ${
                            call.is_simulated
                              ? "bg-amber-100 text-amber-800"
                              : "bg-emerald-100 text-emerald-800"
                          }`}
                        >
                          {call.is_simulated ? "SIM" : "LIVE"}
                        </span>
                      </div>
                      {call.hotel_name && (
                        <div className="text-xs text-slate-500">{call.hotel_name}</div>
                      )}
                    </td>
                    <td className="py-3 px-4 font-mono text-xs text-slate-600">
                      {call.phone_number}
                    </td>
                    <td className="py-3 px-4">
                      <StatusBadge value={call.status} />
                    </td>
                    <td className="py-3 px-4 text-slate-600">
                      {call.duration_seconds !== null ? `${call.duration_seconds}s` : "—"}
                    </td>
                    <td className="py-3 px-4">
                      <StatusBadge value={call.overall_sentiment} />
                    </td>
                    <td className="py-3 px-4 font-medium text-slate-800">
                      {call.satisfaction_score ? `${call.satisfaction_score}/5` : "—"}
                    </td>
                    <td className="py-3 px-4">
                      <StatusBadge value={call.whatsapp_status} />
                    </td>
                    <td className="py-3 px-4 text-xs text-slate-500">
                      {new Date(call.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
