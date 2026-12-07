import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppContent } from "../App";
import { AddGuestCallModal } from "../components/AddGuestCallModal";
import { api } from "../services/api";

describe("AI Feedback Agent Frontend", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it("renders dashboard KPIs, navigation, and recent activity", async () => {
    vi.spyOn(api, "ensureSession").mockResolvedValue({
      email: "admin@feedbackai.local",
      role: "admin",
      name: "Admin",
    });
    vi.spyOn(api, "getAnalyticsOverview").mockResolvedValue({
      total_calls: 12,
      completed_calls: 10,
      in_progress_calls: 1,
      failed_calls: 1,
      positive_feedback: 7,
      negative_feedback: 2,
      neutral_feedback: 0,
      mixed_feedback: 1,
      average_satisfaction_score: 4.3,
      call_completion_rate: 83.3,
      average_call_duration_seconds: 64.0,
      whatsapp_sent: 7,
      whatsapp_delivered: 6,
      whatsapp_failed: 0,
      whatsapp_delivery_rate: 85.7,
    });
    vi.spyOn(api, "getSentimentDistribution").mockResolvedValue([
      { sentiment: "positive", count: 7, percentage: 70 },
      { sentiment: "negative", count: 2, percentage: 20 },
      { sentiment: "mixed", count: 1, percentage: 10 },
      { sentiment: "neutral", count: 0, percentage: 0 },
    ]);
    vi.spyOn(api, "getCallTrends").mockResolvedValue([
      {
        date: "2026-12-06",
        total_calls: 12,
        completed_calls: 10,
        positive_calls: 7,
        negative_calls: 2,
        avg_satisfaction: 4.3,
      },
    ]);
    vi.spyOn(api, "getCalls").mockResolvedValue({
      items: [
        {
          id: "call-1",
          guest_id: "guest-1",
          guest_name: "Aarav Mehta",
          phone_number: "+919820112233",
          hotel_name: "Treebo Lotus",
          preferred_language: "en",
          review_url: "https://g.page/r/example/review",
          status: "COMPLETED",
          is_simulated: true,
          simulation_scenario: "positive",
          telephony_provider: "mock",
          exotel_call_sid: "mock_exo_1",
          duration_seconds: 62,
          retry_count: 0,
          scheduled_at: null,
          started_at: null,
          ended_at: null,
          created_at: new Date().toISOString(),
          overall_sentiment: "positive",
          satisfaction_score: 5,
          whatsapp_status: "DELIVERED",
        },
      ],
      total: 1,
      page: 1,
      page_size: 10,
    });
    vi.spyOn(api, "getLLMConfig").mockResolvedValue({
      provider: "mock",
      openai: { model: "gpt-4.1-mini", temperature: 0.4, max_tokens: 1024 },
      gemini: { model: "gemini-2.5-flash", temperature: 0.4, max_tokens: 1024 },
      mistral: { model: "mistral-small-latest", temperature: 0.4, max_tokens: 1024 },
      mock: { model: "mock-hospitality-v1", temperature: 0.3, max_tokens: 1024 },
      configured_keys: { openai: false, gemini: false, mistral: false, mock: true },
    });
    vi.spyOn(api, "getIntegrationsConfig").mockResolvedValue({
      demo_mode: true,
      telephony_provider: "mock",
      whatsapp_provider: "mock",
      stt_provider: "mock",
      tts_provider: "mock",
      review_eligibility_min_score: 4,
      default_review_url: "https://g.page/r/example/review",
      recording_retention_days: 30,
      configured_integrations: { exotel: false, gupshup: false, openai_speech: false, mock: true },
    });

    render(
      <MemoryRouter>
        <AppContent />
      </MemoryRouter>
    );

    expect(await screen.findByText("AI Feedback Agent")).toBeInTheDocument();
    expect(await screen.findByText("Aarav Mehta")).toBeInTheDocument();
    expect(screen.getByText("4.3 / 5")).toBeInTheDocument();
    expect(screen.getByText("LLM: MOCK")).toBeInTheDocument();
    expect(screen.getByText("Demo Mode")).toBeInTheDocument();
  });

  it("validates consent and submits Add Guest & Initiate Call modal", async () => {
    const user = userEvent.setup();
    const createCallMock = vi.spyOn(api, "createCall").mockResolvedValue({
      id: "call-99",
      guest_id: "guest-99",
      guest_name: "Neha Gupta",
      phone_number: "+919811112222",
      hotel_name: "Grand Stay",
      preferred_language: "en",
      review_url: "https://g.page/r/hotel/review",
      status: "CREATED",
      is_simulated: true,
      simulation_scenario: "positive",
      telephony_provider: "mock",
      exotel_call_sid: null,
      duration_seconds: null,
      retry_count: 0,
      max_retries: 3,
      scheduled_at: null,
      started_at: null,
      ended_at: null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      checkout_date: null,
      stay_context: null,
      additional_notes: null,
      consent_given: true,
      consent_timestamp: null,
      whatsapp_consent: true,
      recording_url: null,
      recording_expires_at: null,
      failure_reason: null,
      overall_sentiment: null,
      satisfaction_score: null,
      whatsapp_status: null,
      session: null,
      feedback: null,
      whatsapp_messages: [],
    });

    const onCreated = vi.fn();
    const onClose = vi.fn();

    render(
      <AddGuestCallModal
        isOpen={true}
        demoMode={true}
        defaultReviewUrl="https://g.page/r/hotel/review"
        onClose={onClose}
        onCreated={onCreated}
      />
    );

    await user.type(screen.getByPlaceholderText("e.g. Aarav Mehta"), "Neha Gupta");
    const phoneInput = screen.getByPlaceholderText("+919876543210");
    await user.clear(phoneInput);
    await user.type(phoneInput, "+919811112222");

    // Attempt submit without consent
    await user.click(screen.getByRole("button", { name: /Initiate Call/i }));
    expect(
      await screen.findByText(/confirm guest communication consent/i)
    ).toBeInTheDocument();
    expect(createCallMock).not.toHaveBeenCalled();

    // Check consent and submit
    const checkboxes = screen.getAllByRole("checkbox");
    await user.click(checkboxes[0]);
    await user.click(screen.getByRole("button", { name: /Initiate Call/i }));

    await waitFor(() => expect(createCallMock).toHaveBeenCalledTimes(1));
    expect(onCreated).toHaveBeenCalledTimes(1);
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
