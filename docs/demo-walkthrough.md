# Demo Walkthrough

This guide walks through testing every product workflow using the built-in Mock & Simulation Mode.

## 1. Quick Call Initiation from the Dashboard

1. Open `http://localhost:3000`.
2. Notice the **Dashboard** displays seeded realistic hospitality calls, KPI cards, Sentiment Distribution, Call Trends, and WhatsApp delivery statistics.
3. Click **`+ Add Guest & Initiate Call`** in the top header.
4. Fill in:
   - **Guest Name**: `Meera Iyer`
   - **Phone Number**: `+919822334455`
   - **Hotel Name**: `Treebo Trend Lotus Suites`
   - **Review URL**: `https://g.page/r/example-hotel/review`
   - **Demo Simulation Scenario**: `Positive Experience`
   - Check the **Communication Consent** checkbox.
5. Click **Initiate Call**.
6. Wait ~2 seconds; the call progresses asynchronously via Celery (`CREATED` → `IN_PROGRESS` → `COMPLETED`), extracts structured feedback, and triggers a simulated WhatsApp review message.
7. Click the new row in **Recent Call Activity** to inspect the full transcript, category-level sentiment, and WhatsApp delivery receipt.

## 2. Interactive Demo Simulator Scenarios

Navigate to **Demo Simulator** (`/simulator`) to test scenarios side-by-side:

- **Scenario 1 — Positive Experience**:
  - Guest praises helpful staff and clean room.
  - Result: `positive` sentiment, `5/5`, `review_eligible=true`, WhatsApp message `DELIVERED`.
- **Scenario 2 — Negative Experience**:
  - Guest reports dirty room and broken AC.
  - Result: `negative` sentiment, `1–2/5`, complaints extracted, `review_eligible=false`, **no WhatsApp message sent**.
- **Scenario 3 — Mixed Experience**:
  - Guest praises staff but reports poor food quality.
  - Result: `mixed` sentiment, category breakdown (`staff: positive`, `food: negative`), `review_eligible=false`.
- **Live Turn-by-Turn Mode**:
  - Switch Simulation Mode to **Live Turn-by-Turn** and click **Start Interactive Call**.
  - Respond as the guest using quick chips or custom messages to watch the explicit finite state machine transition from `GREETING` → `CONSENT_CHECK` → `OVERALL_FEEDBACK` → `FOLLOW_UP` → `COMPLETED`.
