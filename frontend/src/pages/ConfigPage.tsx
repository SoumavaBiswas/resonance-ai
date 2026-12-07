import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, KeyRound, Save, Sliders } from "lucide-react";
import { api } from "../services/api";
import type { IntegrationsConfig, LLMConfig } from "../types";

interface Props {
  onConfigSaved: () => void;
}

export const ConfigPage: React.FC<Props> = ({ onConfigSaved }) => {
  const [llm, setLlm] = useState<LLMConfig | null>(null);
  const [integrations, setIntegrations] = useState<IntegrationsConfig | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.getLLMConfig(), api.getIntegrationsConfig()])
      .then(([l, i]) => {
        setLlm(l);
        setIntegrations(i);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load configuration"));
  }, []);

  const handleSaveLLM = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!llm) return;
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const updated = await api.updateLLMConfig({
        provider: llm.provider,
        openai: llm.openai,
        gemini: llm.gemini,
        mistral: llm.mistral,
      });
      setLlm(updated);
      setMessage(`Active LLM provider updated to '${updated.provider}'.`);
      onConfigSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save LLM config");
    } finally {
      setSaving(false);
    }
  };

  const handleSaveIntegrations = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!integrations) return;
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const updated = await api.updateIntegrationsConfig({
        demo_mode: integrations.demo_mode,
        telephony_provider: integrations.telephony_provider,
        whatsapp_provider: integrations.whatsapp_provider,
        stt_provider: integrations.stt_provider,
        tts_provider: integrations.tts_provider,
        review_eligibility_min_score: integrations.review_eligibility_min_score,
        default_review_url: integrations.default_review_url,
        recording_retention_days: integrations.recording_retention_days,
      });
      setIntegrations(updated);
      setMessage("Integration & business rule configuration saved.");
      onConfigSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save integration config");
    } finally {
      setSaving(false);
    }
  };

  if (!llm || !integrations) {
    return <div className="py-12 text-center text-slate-500">Loading configuration...</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Platform Configuration</h1>
        <p className="text-sm text-slate-500">
          Switch LLM providers, adjust review eligibility rules, and toggle mock vs live
          integrations. API keys remain securely on the backend.
        </p>
      </div>

      {message && (
        <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-sm text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4" />
          {message}
        </div>
      )}
      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-sm text-rose-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* LLM Provider Configuration */}
        <form
          onSubmit={handleSaveLLM}
          className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-5"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
              <Cpu className="w-5 h-5 text-indigo-600" /> LLM Provider Abstraction
            </h2>
            <span className="text-xs text-slate-500 flex items-center gap-1">
              <KeyRound className="w-3.5 h-3.5" /> Backend Keys Only
            </span>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1.5">
              Active LLM Provider
            </label>
            <select
              value={llm.provider}
              onChange={(e) =>
                setLlm({ ...llm, provider: e.target.value as LLMConfig["provider"] })
              }
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="mock">Mock Hospitality LLM (Offline Demo)</option>
              <option value="openai">
                OpenAI ({llm.configured_keys.openai ? "Key Configured" : "No Key in Env"})
              </option>
              <option value="gemini">
                Google Gemini ({llm.configured_keys.gemini ? "Key Configured" : "No Key in Env"})
              </option>
              <option value="mistral">
                Mistral AI ({llm.configured_keys.mistral ? "Key Configured" : "No Key in Env"})
              </option>
            </select>
          </div>

          {(["openai", "gemini", "mistral"] as const).map((pname) => (
            <div key={pname} className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase text-slate-700">{pname}</span>
                <span
                  className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${
                    llm.configured_keys[pname]
                      ? "bg-emerald-100 text-emerald-700"
                      : "bg-slate-200 text-slate-600"
                  }`}
                >
                  {llm.configured_keys[pname] ? "API Key Loaded" : "Env Key Not Set"}
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2">
                <div className="col-span-3 sm:col-span-1">
                  <label className="block text-[11px] text-slate-500 mb-0.5">Model</label>
                  <input
                    type="text"
                    value={llm[pname].model}
                    onChange={(e) =>
                      setLlm({
                        ...llm,
                        [pname]: { ...llm[pname], model: e.target.value },
                      })
                    }
                    className="w-full rounded border border-slate-300 px-2 py-1 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-500 mb-0.5">Temperature</label>
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="1.5"
                    value={llm[pname].temperature}
                    onChange={(e) =>
                      setLlm({
                        ...llm,
                        [pname]: {
                          ...llm[pname],
                          temperature: parseFloat(e.target.value) || 0.4,
                        },
                      })
                    }
                    className="w-full rounded border border-slate-300 px-2 py-1 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-500 mb-0.5">Max Tokens</label>
                  <input
                    type="number"
                    min="64"
                    max="8192"
                    value={llm[pname].max_tokens}
                    onChange={(e) =>
                      setLlm({
                        ...llm,
                        [pname]: {
                          ...llm[pname],
                          max_tokens: parseInt(e.target.value, 10) || 1024,
                        },
                      })
                    }
                    className="w-full rounded border border-slate-300 px-2 py-1 text-xs"
                  />
                </div>
              </div>
            </div>
          ))}

          <button
            type="submit"
            disabled={saving}
            className="w-full py-2.5 px-4 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 flex items-center justify-center gap-2"
          >
            <Save className="w-4 h-4" /> Save LLM Configuration
          </button>
        </form>

        {/* Integrations & Business Rules */}
        <form
          onSubmit={handleSaveIntegrations}
          className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-5"
        >
          <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
            <Sliders className="w-5 h-5 text-indigo-600" /> Telephony, WhatsApp &amp; Business Rules
          </h2>

          <label className="flex items-center justify-between p-3.5 rounded-lg bg-amber-50 border border-amber-200 cursor-pointer">
            <div>
              <div className="text-sm font-semibold text-amber-900">Demo Simulation Mode</div>
              <div className="text-xs text-amber-700">
                When enabled, new calls use simulated mock adapters by default.
              </div>
            </div>
            <input
              type="checkbox"
              checked={integrations.demo_mode}
              onChange={(e) =>
                setIntegrations({ ...integrations, demo_mode: e.target.checked })
              }
              className="h-4 w-4 rounded text-indigo-600"
            />
          </label>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Telephony Adapter
              </label>
              <select
                value={integrations.telephony_provider}
                onChange={(e) =>
                  setIntegrations({
                    ...integrations,
                    telephony_provider: e.target.value as "mock" | "exotel",
                  })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="mock">Mock Exotel</option>
                <option value="exotel">
                  Exotel ({integrations.configured_integrations.exotel ? "Configured" : "Missing Env"})
                </option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                WhatsApp Adapter
              </label>
              <select
                value={integrations.whatsapp_provider}
                onChange={(e) =>
                  setIntegrations({
                    ...integrations,
                    whatsapp_provider: e.target.value as "mock" | "gupshup",
                  })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="mock">Mock Gupshup</option>
                <option value="gupshup">
                  Gupshup ({integrations.configured_integrations.gupshup ? "Configured" : "Missing Env"})
                </option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">STT Provider</label>
              <select
                value={integrations.stt_provider}
                onChange={(e) =>
                  setIntegrations({
                    ...integrations,
                    stt_provider: e.target.value as "mock" | "whisper",
                  })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="mock">Mock STT</option>
                <option value="whisper">OpenAI Whisper</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">TTS Provider</label>
              <select
                value={integrations.tts_provider}
                onChange={(e) =>
                  setIntegrations({
                    ...integrations,
                    tts_provider: e.target.value as "mock" | "openai",
                  })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="mock">Mock TTS</option>
                <option value="openai">OpenAI TTS</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 pt-2 border-t border-slate-100">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Min Satisfaction Score for Review (1–5)
              </label>
              <input
                type="number"
                min={1}
                max={5}
                value={integrations.review_eligibility_min_score}
                onChange={(e) =>
                  setIntegrations({
                    ...integrations,
                    review_eligibility_min_score: parseInt(e.target.value, 10) || 4,
                  })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Recording Retention (Days)
              </label>
              <input
                type="number"
                min={1}
                max={365}
                value={integrations.recording_retention_days}
                onChange={(e) =>
                  setIntegrations({
                    ...integrations,
                    recording_retention_days: parseInt(e.target.value, 10) || 30,
                  })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">
              Default Review URL
            </label>
            <input
              type="url"
              value={integrations.default_review_url}
              onChange={(e) =>
                setIntegrations({ ...integrations, default_review_url: e.target.value })
              }
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <button
            type="submit"
            disabled={saving}
            className="w-full py-2.5 px-4 rounded-xl bg-slate-900 text-white text-sm font-semibold hover:bg-slate-800 flex items-center justify-center gap-2"
          >
            <Save className="w-4 h-4" /> Save Integration Settings
          </button>
        </form>
      </div>
    </div>
  );
};
