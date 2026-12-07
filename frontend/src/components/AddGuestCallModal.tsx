import React, { useState } from "react";
import { PhoneCall, ShieldCheck, X } from "lucide-react";
import { api } from "../services/api";
import type { CallDetail, CreateCallPayload } from "../types";

interface Props {
  isOpen: boolean;
  demoMode: boolean;
  defaultReviewUrl?: string;
  onClose: () => void;
  onCreated: (call: CallDetail) => void;
}

export const AddGuestCallModal: React.FC<Props> = ({
  isOpen,
  demoMode,
  defaultReviewUrl,
  onClose,
  onCreated,
}) => {
  const [guestName, setGuestName] = useState("");
  const [phoneNumber, setPhoneNumber] = useState("+91");
  const [preferredLanguage, setPreferredLanguage] = useState("en");
  const [hotelName, setHotelName] = useState("");
  const [checkoutDate, setCheckoutDate] = useState("");
  const [stayContext, setStayContext] = useState("");
  const [reviewUrl, setReviewUrl] = useState(defaultReviewUrl || "");
  const [simulationScenario, setSimulationScenario] = useState("positive");
  const [consentGiven, setConsentGiven] = useState(false);
  const [whatsappConsent, setWhatsappConsent] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!guestName.trim()) {
      setError("Guest name is required.");
      return;
    }
    if (!phoneNumber.trim() || phoneNumber.trim().length < 7) {
      setError("Please enter a valid phone number with country code.");
      return;
    }
    if (!consentGiven) {
      setError("Please confirm guest communication consent before initiating the call.");
      return;
    }

    const payload: CreateCallPayload = {
      guest_name: guestName.trim(),
      phone_number: phoneNumber.trim(),
      preferred_language: preferredLanguage,
      hotel_name: hotelName.trim() || undefined,
      checkout_date: checkoutDate ? new Date(checkoutDate).toISOString() : undefined,
      stay_context: stayContext.trim() || undefined,
      review_url: reviewUrl.trim() || undefined,
      consent_given: consentGiven,
      whatsapp_consent: whatsappConsent,
      is_simulated: demoMode,
      simulation_scenario: demoMode ? simulationScenario : undefined,
    };

    setSubmitting(true);
    try {
      const created = await api.createCall(payload);
      onCreated(created);
      // Reset fields
      setGuestName("");
      setPhoneNumber("+91");
      setHotelName("");
      setCheckoutDate("");
      setStayContext("");
      setConsentGiven(false);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to initiate call");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="add-guest-modal-title"
    >
      <div className="bg-white rounded-2xl shadow-xl border border-slate-200 w-full max-w-lg max-h-[92vh] overflow-y-auto">
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-lg bg-indigo-50 text-indigo-600">
              <PhoneCall className="w-5 h-5" />
            </div>
            <div>
              <h2 id="add-guest-modal-title" className="text-lg font-semibold text-slate-900">
                Add Guest &amp; Initiate Call
              </h2>
              <p className="text-xs text-slate-500">
                {demoMode ? "Simulated Demo Mode active" : "Live Telephony Mode active"}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-5">
          {error && (
            <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-sm text-rose-700">
              {error}
            </div>
          )}

          {/* Guest Information */}
          <div className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Guest Information
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">
                  Guest Name <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  required
                  value={guestName}
                  onChange={(e) => setGuestName(e.target.value)}
                  placeholder="e.g. Aarav Mehta"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">
                  Phone Number <span className="text-rose-500">*</span>
                </label>
                <input
                  type="tel"
                  required
                  value={phoneNumber}
                  onChange={(e) => setPhoneNumber(e.target.value)}
                  placeholder="+919876543210"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none"
                />
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">
                Preferred Language
              </label>
              <select
                value={preferredLanguage}
                onChange={(e) => setPreferredLanguage(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none"
              >
                <option value="en">English (en)</option>
                <option value="hi">Hindi (hi)</option>
                <option value="ta">Tamil (ta)</option>
                <option value="te">Telugu (te)</option>
                <option value="kn">Kannada (kn)</option>
              </select>
            </div>
          </div>

          {/* Stay Information */}
          <div className="space-y-3 pt-2 border-t border-slate-100">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Stay Information (Optional)
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">
                  Hotel / Property Name
                </label>
                <input
                  type="text"
                  value={hotelName}
                  onChange={(e) => setHotelName(e.target.value)}
                  placeholder="e.g. Treebo Trend Lotus"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">
                  Checkout Date
                </label>
                <input
                  type="date"
                  value={checkoutDate}
                  onChange={(e) => setCheckoutDate(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none"
                />
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">
                Stay Context / Additional Notes
              </label>
              <textarea
                rows={2}
                value={stayContext}
                onChange={(e) => setStayContext(e.target.value)}
                placeholder="e.g. Deluxe Room 302, 2-night business stay"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none"
              />
            </div>
          </div>

          {/* Review & Demo Scenario */}
          <div className="space-y-3 pt-2 border-t border-slate-100">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Review Configuration
            </h3>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">
                Review URL (Optional)
              </label>
              <input
                type="url"
                value={reviewUrl}
                onChange={(e) => setReviewUrl(e.target.value)}
                placeholder="https://g.page/r/your-hotel/review"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none"
              />
            </div>

            {demoMode && (
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">
                  Demo Simulation Scenario
                </label>
                <select
                  value={simulationScenario}
                  onChange={(e) => setSimulationScenario(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 outline-none"
                >
                  <option value="positive">Positive Experience (Triggers WhatsApp)</option>
                  <option value="negative">Negative Experience (Room &amp; AC Issues)</option>
                  <option value="mixed">Mixed Experience (Great Staff, Poor Food)</option>
                  <option value="busy">Guest Busy</option>
                  <option value="no_answer">No Answer</option>
                </select>
              </div>
            )}
          </div>

          {/* Consent */}
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5">
            <label className="flex items-start gap-2.5 cursor-pointer">
              <input
                type="checkbox"
                checked={consentGiven}
                onChange={(e) => setConsentGiven(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              />
              <span className="text-sm text-slate-700">
                <span className="font-medium text-slate-900">Communication Consent:</span> I confirm
                the guest has consented to receiving an automated post-stay feedback call.{" "}
                <span className="text-rose-500">*</span>
              </span>
            </label>
            <label className="flex items-center gap-2.5 cursor-pointer pl-0.5">
              <input
                type="checkbox"
                checked={whatsappConsent}
                onChange={(e) => setWhatsappConsent(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              />
              <span className="text-xs text-slate-600 flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
                Guest opted in to receive WhatsApp review request if eligible
              </span>
            </label>
          </div>

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg border border-slate-300 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-5 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-60 flex items-center gap-2 shadow-sm"
            >
              <PhoneCall className="w-4 h-4" />
              {submitting ? "Initiating..." : "Initiate Call"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
