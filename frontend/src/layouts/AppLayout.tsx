import React from "react";
import { NavLink } from "react-router-dom";
import {
  Bot,
  History,
  LayoutDashboard,
  PhoneCall,
  PlayCircle,
  Settings,
  Sparkles,
} from "lucide-react";
import type { IntegrationsConfig, LLMConfig, UserProfile } from "../types";

interface Props {
  children: React.ReactNode;
  llmConfig: LLMConfig | null;
  integrationsConfig: IntegrationsConfig | null;
  user: UserProfile | null;
  onOpenNewCall: () => void;
}

export const AppLayout: React.FC<Props> = ({
  children,
  llmConfig,
  integrationsConfig,
  user,
  onOpenNewCall,
}) => {
  const navItems = [
    { to: "/", label: "Dashboard", icon: LayoutDashboard },
    { to: "/calls", label: "Call History", icon: History },
    { to: "/simulator", label: "Demo Simulator", icon: PlayCircle },
    { to: "/config", label: "Configuration", icon: Settings },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="sticky top-0 z-30 bg-white border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6">
            <div className="flex items-center gap-2.5">
              <div className="h-9 w-9 rounded-xl bg-indigo-600 text-white flex items-center justify-center shadow-sm">
                <Bot className="w-5 h-5" />
              </div>
              <div>
                <span className="font-bold text-slate-900 tracking-tight block leading-none">
                  AI Feedback Agent
                </span>
                <span className="text-[11px] text-slate-500">Hospitality Voice AI</span>
              </div>
            </div>

            <nav className="hidden md:flex items-center gap-1">
              {navItems.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === "/"}
                  className={({ isActive }) =>
                    `px-3 py-2 rounded-lg text-sm font-medium flex items-center gap-2 transition-colors ${
                      isActive
                        ? "bg-indigo-50 text-indigo-700"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`
                  }
                >
                  <Icon className="w-4 h-4" />
                  {label}
                </NavLink>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-3">
            {/* LLM & Integration Status Pills */}
            <div className="hidden lg:flex items-center gap-2">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-indigo-50 text-indigo-700 border border-indigo-200">
                <Sparkles className="w-3.5 h-3.5" />
                LLM: {llmConfig ? llmConfig.provider.toUpperCase() : "MOCK"}
              </span>
              <span
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${
                  integrationsConfig?.demo_mode !== false
                    ? "bg-amber-50 text-amber-800 border-amber-200"
                    : "bg-emerald-50 text-emerald-700 border-emerald-200"
                }`}
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    integrationsConfig?.demo_mode !== false ? "bg-amber-500" : "bg-emerald-500"
                  }`}
                />
                {integrationsConfig?.demo_mode !== false ? "Demo Mode" : "Live Telephony"}
              </span>
            </div>

            {user && (
              <span className="hidden sm:inline-block text-xs text-slate-500 px-2 py-1 rounded bg-slate-100">
                {user.role}
              </span>
            )}

            <button
              type="button"
              onClick={onOpenNewCall}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 shadow-sm transition-colors"
            >
              <PhoneCall className="w-4 h-4" />
              <span>+ Add Guest &amp; Initiate Call</span>
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {children}
      </main>
    </div>
  );
};
