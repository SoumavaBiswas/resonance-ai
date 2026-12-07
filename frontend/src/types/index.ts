export interface UserProfile {
  email: string;
  role: string;
  name: string;
}

export interface ConversationMessage {
  id: string;
  speaker: "ai" | "guest" | "system";
  sequence_number: number;
  content: string;
  state_at_turn: string;
  audio_duration_ms: number | null;
  stt_confidence: number | null;
  detected_language: string | null;
  timestamp: string;
}

export interface ConversationSession {
  id: string;
  call_id: string;
  state: string;
  detected_language: string | null;
  turn_count: number;
  ambiguity_count: number;
  silence_count: number;
  covered_topics: string[];
  llm_provider: string | null;
  llm_model: string | null;
  started_at: string;
  ended_at: string | null;
  messages: ConversationMessage[];
}

export interface FeedbackRecord {
  id: string;
  call_id: string;
  guest_id: string;
  overall_sentiment: "positive" | "neutral" | "negative" | "mixed";
  satisfaction_score: number;
  categories: Record<string, string>;
  complaints: string[];
  suggestions: string[];
  positive_comments: string[];
  summary: string;
  confidence: number | null;
  unresolved_serious_complaint: boolean;
  review_eligible: boolean;
  eligibility_reason: string | null;
  created_at: string;
}

export interface WhatsAppMessage {
  id: string;
  call_id: string;
  provider: string;
  destination_phone: string;
  template_id: string | null;
  message_content: string;
  review_url: string;
  gupshup_message_id: string | null;
  status: string;
  retry_count: number;
  error_reason: string | null;
  sent_at: string | null;
  delivered_at: string | null;
  read_at: string | null;
  created_at: string;
}

export interface CallSummary {
  id: string;
  guest_id: string;
  guest_name: string;
  phone_number: string;
  hotel_name: string | null;
  preferred_language: string;
  review_url: string | null;
  status: string;
  is_simulated: boolean;
  simulation_scenario: string | null;
  telephony_provider: string;
  exotel_call_sid: string | null;
  duration_seconds: number | null;
  retry_count: number;
  scheduled_at: string | null;
  started_at: string | null;
  ended_at: string | null;
  created_at: string;
  overall_sentiment: string | null;
  satisfaction_score: number | null;
  whatsapp_status: string | null;
}

export interface CallDetail extends CallSummary {
  checkout_date: string | null;
  stay_context: string | null;
  additional_notes: string | null;
  consent_given: boolean;
  consent_timestamp: string | null;
  whatsapp_consent: boolean;
  recording_url: string | null;
  recording_expires_at: string | null;
  max_retries: number;
  failure_reason: string | null;
  updated_at: string;
  session: ConversationSession | null;
  feedback: FeedbackRecord | null;
  whatsapp_messages: WhatsAppMessage[];
}

export interface PaginatedCalls {
  items: CallSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface CreateCallPayload {
  guest_name: string;
  phone_number: string;
  hotel_name?: string;
  preferred_language?: string;
  review_url?: string;
  checkout_date?: string;
  stay_context?: string;
  additional_notes?: string;
  consent_given: boolean;
  whatsapp_consent?: boolean;
  is_simulated?: boolean;
  simulation_scenario?: string;
}

export interface SimulateTurnResponse {
  call_id: string;
  call_status: string;
  conversation_state: string;
  ai_reply: string;
  should_end_call: boolean;
  outcome: string;
  feedback: FeedbackRecord | null;
  whatsapp_message: WhatsAppMessage | null;
}

export interface AnalyticsOverview {
  total_calls: number;
  completed_calls: number;
  in_progress_calls: number;
  failed_calls: number;
  positive_feedback: number;
  negative_feedback: number;
  neutral_feedback: number;
  mixed_feedback: number;
  average_satisfaction_score: number;
  call_completion_rate: number;
  average_call_duration_seconds: number;
  whatsapp_sent: number;
  whatsapp_delivered: number;
  whatsapp_failed: number;
  whatsapp_delivery_rate: number;
}

export interface SentimentDistributionItem {
  sentiment: string;
  count: number;
  percentage: number;
}

export interface CallTrendPoint {
  date: string;
  total_calls: number;
  completed_calls: number;
  positive_calls: number;
  negative_calls: number;
  avg_satisfaction: number | null;
}

export interface ProviderModelConfig {
  model: string;
  temperature: number;
  max_tokens: number;
}

export interface LLMConfig {
  provider: "openai" | "gemini" | "mistral" | "mock";
  openai: ProviderModelConfig;
  gemini: ProviderModelConfig;
  mistral: ProviderModelConfig;
  mock: ProviderModelConfig;
  configured_keys: Record<string, boolean>;
}

export interface IntegrationsConfig {
  demo_mode: boolean;
  telephony_provider: "mock" | "exotel";
  whatsapp_provider: "mock" | "gupshup";
  stt_provider: "mock" | "whisper";
  tts_provider: "mock" | "openai";
  review_eligibility_min_score: number;
  default_review_url: string;
  recording_retention_days: number;
  configured_integrations: Record<string, boolean>;
}
