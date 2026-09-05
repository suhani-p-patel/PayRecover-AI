# PayRecover AI: AI-Powered Payment Revenue Recovery

**Razorpay Buildathon — Track 3: AI Revenue Recovery**

PayRecover AI is an autonomous, intelligent revenue recovery engine designed to transform failed digital payment transactions into recovered revenue. Built with **Django**, **Google Gemini AI**, and **Bootstrap 5**, the platform diagnoses payment failure root causes, evaluates bounded business recovery strategies, executes simulated recovery actions, and tracks full lifecycle telemetry in real time.

---

## 📌 Problem Statement & Solution

### Problem
Digital businesses lose significant revenue daily due to payment checkout failures (insufficient funds, bank declines, network timeouts, expired cards, and customer dropouts). Traditional recovery relies on blunt, static retries or manual intervention, causing poor recovery rates and customer friction.

### Solution
**PayRecover AI** provides an end-to-end autonomous agent workflow:
1. **Detect**: Webhook events capture payment failures immediately.
2. **Analyze**: Google Gemini AI diagnoses the root cause and predicts recovery probability.
3. **Decide**: A bounded business rule engine applies risk guardrails to select optimal recovery actions.
4. **Recover**: Simulated targeted recovery actions (smart retries, payment links, customer reminders) execute autonomously.
5. **Measure & Log**: 100% audit logging records every decision step and attributes recovered revenue.

---

## 🚀 Key Features

- **Production Landing Page & Live Sandbox Demo**: Interactive landing page (`/`) featuring a 5-stage agent workflow visualizer, live telemetry summary grid, and interactive recovery execution widget.
- **KPI Dashboard**: Real-time metrics for Revenue at Risk, Revenue Recovered, Recovery Rate (%), Average Recovery Probability, and filterable payment transaction tables.
- **Gemini AI Failure Diagnostic**: Decoupled service layer producing structured JSON outputs for root cause analysis, reasoning, urgency rating, and action recommendations.
- **Bounded Recovery Decision Engine**: 9 deterministic business safety rules enforcing retry limits ($\le 3$), confidence thresholds ($\ge 80\%$), low probability review triggers ($<30\%$), and high-value transaction escalations.
- **Autonomous Recovery Agent**: 6-stage lifecycle worker (`DETECT → ANALYZE → DECIDE → ACT → MEASURE → LOG`) supporting single and batch transaction recovery operations.
- **Revenue Recovery Analytics**: 10 database-calculated KPIs and 5 interactive Chart.js charts (Failure Reasons, Revenue by Action, Recovery Success Rate, Risk vs Recovery, Payment Status Distribution) with custom date filtering.
- **100% Traceable Audit Trail**: Dedicated Audit Log viewer and visual payment lifecycle timeline for complete decision auditing.
- **Comprehensive Unit Testing**: 27 automated tests covering models, services, decision engines, agent workflows, analytics, and audit logging.

---

## 🧠 AI & System Architecture

```mermaid
graph TD
    A[Payment Failure Event] -->|Detect| B(PaymentTransaction Model)
    B -->|Analyze| C[Gemini AI Service Layer]
    C -->|Structured JSON Output| D[RecoveryDecisionEngine]
    D -->|Apply Bounded Rules| E[RecoveryDecision Strategy]
    E -->|Execute Action| F[AIRecoveryAgent]
    F -->|Simulate Outcome| G[Update Transaction & Revenue]
    F -->|Record Audit Event| H[(AuditLog Database)]
```

### Bounded Decision Rules Engine
- **High Recovery Probability ($\ge 80\%$)**: Prioritize immediate recovery strategy.
- **Temporary Technical Failure**: Recommend immediate or delayed payment retry.
- **Customer Abandonment**: Recommend custom payment reminder or direct payment link.
- **Retry Count Limit ($\ge 3$)**: Suppress retries; escalate for manual review.
- **Low Recovery Probability ($< 30\%$)**: Suppress automated retry; mark for manual review.
- **High-Value Transaction ($> ₹10,000$) with Low Confidence**: Escalate to finance operations.

---

## 🛠️ Technology Stack

- **Backend**: Python 3.14, Django 6.0
- **AI Integration**: Google Gemini API (`google-genai` SDK, Model: `gemini-2.5-flash` / `gemini-1.5-flash`)
- **Database**: SQLite3
- **Frontend**: HTML5, Vanilla CSS3 (Custom Design System), Bootstrap 5.3, Chart.js, Bootstrap Icons
- **Testing**: Django Test Runner & `unittest.mock`

---

## 📊 Database Models & Schema

1. **`PaymentTransaction`**: Core record storing transaction ID, customer ID, amount, currency, status (`SUCCESS`, `FAILED`, `PENDING`), failure reason, payment method, retry count, recovery status (`NOT_ANALYZED`, `AT_RISK`, `RECOVERED`, `FAILED`, `ESCALATED`), recovery probability, recovery action, and recovered amount.
2. **`RecoveryDecision`**: Bounded strategy decisions linking transactions, decision type (`RETRY`, `SEND_REMINDER`, `SEND_PAYMENT_LINK`, `WAIT_AND_RETRY`, `ESCALATE`, `NO_ACTION`), reason, confidence score, execution flag, and outcome details.
3. **`AuditLog`**: Immutable audit event log recording transaction reference, event type (`PAYMENT_DETECTED`, `AI_ANALYZED`, `RECOVERY_DECIDED`, `RECOVERY_EXECUTED`, `RECOVERY_SUCCESS`, `RECOVERY_FAILED`, `ESCALATED`), action details, reasoning, confidence, and timestamp.

---

## ⚙️ Setup & Installation

### Prerequisites
- Python 3.10+ installed

### 1. Clone & Navigate
```bash
git clone <repository-url>
cd My_Project
```

### 2. Virtual Environment Setup
- **Windows (PowerShell)**:
  ```powershell
  .\venv\Scripts\Activate.ps1
  ```
- **Linux / macOS**:
  ```bash
  source venv/bin/activate
  ```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Create a `.env` file in the project root directory (note: `.env` is ignored in `.gitignore`):
```env
GEMINI_API_KEY=your_actual_gemini_api_key_here
SECRET_KEY=django-insecure-payrecover-ai-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
```

### 5. Run Database Migrations & Seed Demo Data
```bash
python manage.py migrate
python manage.py seed_transactions
```

### 6. Start Development Server
```bash
python manage.py runserver
```
Open browser at: `http://127.0.0.1:8000/`

---

## 🧪 Automated Testing

Run the Django unit test suite (27 tests):
```bash
python manage.py test core
```
*Tests utilize mocked AI services to ensure fast, zero-network-dependency offline execution.*

---

## 🎯 Demonstration Walkthrough

1. **Home Landing Page (`/`)**: View system architecture, live telemetry summary grid, 5-stage workflow cards, and the **Live Interactive Recovery Demonstration** widget. Click **"Trigger AI Agent Recovery Now"** on `TXN_RZP_1005` to watch the agent analyze, decide, and recover revenue live.
2. **Dashboard (`/dashboard/`)**: Monitor total transactions, failed revenue, revenue at risk, revenue recovered, and filter transactions by status or failure reason.
3. **Recovery Queue (`/recovery/`)**: Execute single-click single payment recoveries or run **"Run AI Recovery Batch"** to process all failed payments across the system.
4. **Analytics Dashboard (`/analytics/`)**: Inspect database-driven revenue analytics and 5 interactive charts filtered by Today, 7 Days, 30 Days, or Custom Date Ranges.
5. **Audit Logs (`/audit-logs/`)**: Search and filter step-by-step decision trails for total regulatory and compliance traceability.
6. **Transaction Detail (`/transactions/<pk>/`)**: Inspect full lifecycle timelines showing every stage from payment failure to AI analysis, decision rules, execution, and outcome.

---

## ⚠️ Simulation & Sandbox Disclaimer

PayRecover AI operates strictly as a **100% simulated sandbox demonstration** for the Razorpay Buildathon. All payment transactions, Gemini AI diagnostics, recovery strategy decisions, simulated actions (retries, payment links, reminders), and financial outcomes are executed within a controlled local database environment. **No real money or live payment gateway APIs are processed.**

---

## 🔮 Limitations & Future Roadmap

- **Live Webhook Ingestion**: In production, integrate Razorpay Webhook listeners (`payment.failed`) for instant event trigger.
- **Omnichannel Communication**: Integrate Twilio SMS / WhatsApp Business API / SendGrid for real customer link delivery.
- **Reinforcement Learning**: Incorporate multi-armed bandit models to continuously adapt recovery probabilities based on historical success rates per customer cohort.
