import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { RefreshCw, Search } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import type { CallSummary } from "../types";

export const CallHistoryPage: React.FC = () => {
  const navigate = useNavigate();
  const [calls, setCalls] = useState<CallSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [sentiment, setSentiment] = useState("");
  const [hotelName, setHotelName] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [loading, setLoading] = useState(false);

  const loadCalls = async () => {
    setLoading(true);
    try {
      const res = await api.getCalls({
        page,
        page_size: 15,
        search: search || undefined,
        status: status || undefined,
        sentiment: sentiment || undefined,
        hotel_name: hotelName || undefined,
        date_from: dateFrom ? new Date(dateFrom).toISOString() : undefined,
        date_to: dateTo ? new Date(dateTo + "T23:59:59Z").toISOString() : undefined,
      });
      setCalls(res.items);
      setTotal(res.total);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCalls();
  }, [page, status, sentiment]);

  const handleFilterSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    loadCalls();
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Call History</h1>
          <p className="text-sm text-slate-500">
            Search and filter all outbound feedback calls ({total} total)
          </p>
        </div>
        <button
          type="button"
          onClick={loadCalls}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {/* Filters */}
      <form
        onSubmit={handleFilterSubmit}
        className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3"
      >
        <div className="lg:col-span-2 relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search guest or phone..."
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-sm focus:border-indigo-500 outline-none"
          />
        </div>

        <select
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
        >
          <option value="">All Statuses</option>
          <option value="COMPLETED">Completed</option>
          <option value="IN_PROGRESS">In Progress</option>
          <option value="INITIATING">Initiating</option>
          <option value="RINGING">Ringing</option>
          <option value="BUSY">Busy</option>
          <option value="NO_ANSWER">No Answer</option>
          <option value="FAILED">Failed</option>
          <option value="CANCELLED">Cancelled</option>
        </select>

        <select
          value={sentiment}
          onChange={(e) => {
            setSentiment(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
        >
          <option value="">All Sentiments</option>
          <option value="positive">Positive</option>
          <option value="mixed">Mixed</option>
          <option value="neutral">Neutral</option>
          <option value="negative">Negative</option>
        </select>

        <input
          type="text"
          value={hotelName}
          onChange={(e) => setHotelName(e.target.value)}
          placeholder="Filter by hotel..."
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none"
        />

        <button
          type="submit"
          className="rounded-lg bg-slate-900 text-white text-sm font-medium px-4 py-2 hover:bg-slate-800"
        >
          Apply Filters
        </button>

        <div className="lg:col-span-3 flex items-center gap-2 text-xs text-slate-500">
          <span>From:</span>
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm text-slate-700"
          />
          <span>To:</span>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm text-slate-700"
          />
        </div>
      </form>

      {/* Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                <th className="py-3 px-4">Guest</th>
                <th className="py-3 px-4">Phone Number</th>
                <th className="py-3 px-4">Call Date</th>
                <th className="py-3 px-4">Call Status</th>
                <th className="py-3 px-4">Duration</th>
                <th className="py-3 px-4">Sentiment</th>
                <th className="py-3 px-4">Satisfaction</th>
                <th className="py-3 px-4">WhatsApp Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {calls.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-10 text-center text-slate-400">
                    {loading ? "Loading calls..." : "No matching calls found."}
                  </td>
                </tr>
              ) : (
                calls.map((c) => (
                  <tr
                    key={c.id}
                    onClick={() => navigate(`/calls/${c.id}`)}
                    className="hover:bg-slate-50 cursor-pointer"
                  >
                    <td className="py-3 px-4">
                      <div className="font-medium text-slate-900 flex items-center gap-2">
                        {c.guest_name}
                        <span
                          className={`text-[10px] px-1.5 py-0.5 rounded font-semibold ${
                            c.is_simulated
                              ? "bg-amber-100 text-amber-800"
                              : "bg-emerald-100 text-emerald-800"
                          }`}
                        >
                          {c.is_simulated ? "SIM" : "LIVE"}
                        </span>
                      </div>
                      {c.hotel_name && <div className="text-xs text-slate-500">{c.hotel_name}</div>}
                    </td>
                    <td className="py-3 px-4 font-mono text-xs text-slate-600">{c.phone_number}</td>
                    <td className="py-3 px-4 text-xs text-slate-500">
                      {new Date(c.created_at).toLocaleString()}
                    </td>
                    <td className="py-3 px-4">
                      <StatusBadge value={c.status} />
                    </td>
                    <td className="py-3 px-4 text-slate-600">
                      {c.duration_seconds !== null ? `${c.duration_seconds}s` : "—"}
                    </td>
                    <td className="py-3 px-4">
                      <StatusBadge value={c.overall_sentiment} />
                    </td>
                    <td className="py-3 px-4 font-medium">
                      {c.satisfaction_score ? `${c.satisfaction_score}/5` : "—"}
                    </td>
                    <td className="py-3 px-4">
                      <StatusBadge value={c.whatsapp_status} />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="px-4 py-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
          <span>
            Page {page} of {Math.max(1, Math.ceil(total / 15))}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="px-3 py-1 rounded border border-slate-300 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page * 15 >= total}
              onClick={() => setPage((p) => p + 1)}
              className="px-3 py-1 rounded border border-slate-300 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
