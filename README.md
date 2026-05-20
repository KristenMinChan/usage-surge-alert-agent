# Usage Surge Alert Agent
### Automating Min — Project 1

A Python-based AI automation pipeline that detects sudden resource
usage surges and generates personalized, contextual alert emails
for each resource owner — with human-in-the-loop approval before
anything is sent.

Built by Min Chan as part of **Automating Min**: a public learning
journey documenting the process of becoming an AI automation
practitioner.

---

## The Problem This Solves

In any organization managing shared computational resources — cloud
compute, Power BI Premium Capacity, Snowflake credits, API quotas —
the same painful pattern repeats:

1. A monitoring report shows someone is consuming far more than normal
2. A human has to manually investigate the cause
3. A generic email gets sent — or never gets sent at all
4. The problem compounds while everyone waits

This tool automates steps 1–3. It detects the surge, reasons about
likely causes using AI, and drafts a specific, contextual alert email
for each owner — ready for human review and forwarding.

**The key insight:** AI-generated emails are fundamentally different
from templates. A template says "your usage is high." AI says "your
Audit Trail Dataflow consumed 4,900 units this week — 10x your normal
average, with 31 failed operations. Given it's a Dataflow, check your
run history and error logs."

Same data. Completely different usefulness.

---

## Architecture
Synthetic CSV data
↓
Surge detection (2x above 2-week average)
↓
PII tokenization (real values stay local)
↓
AI email drafting (Gemini sees tokens only)
↓
PII restoration (real values swapped back locally)
↓
HTML digest email → operator review inbox
↓
Human reviews, edits if needed, forwards to owner
↓
Alert delivered

**Design principles:**
- Human in the loop — always. No automated sending without approval.
- PII never leaves the local environment.
- One API call per record — not batch — for isolated, focused reasoning.
- Synthetic data only — no real company data ever used.
- Email is the approval interface — no web server, no terminal commands.
  Works from any device including mobile.

---

## Tech Stack

- **Python 3.9**
- **Google Gemini API** (free tier) — `gemini-2.5-flash`
- **google-genai** — Gemini SDK
- **python-dotenv** — secure API key management
- **smtplib** — Python standard library email sending (Day 3)
- **Git** — version control with clean commit history

---

## Project Structure
AI Project - Automating Min/
├── .env                     ← API keys and credentials (gitignored)
├── .gitignore               ← protects .env, .idea, .DS_Store, outputs
├── alert_agent.py           ← main script
├── data/
│   └── capacity_data.csv   ← synthetic usage data (8 workspaces)
├── outputs/
│   └── surge_alerts.txt    ← generated alert emails (gitignored)
└── README.md                ← this file
---

## Key Concepts Implemented

### Surge Detection
Compares current week usage against 2-week average.
Flags any resource consuming 2x or more above its normal baseline.

```python
two_week_avg = (usage_last_week + usage_two_weeks_ago) / 2
surge_ratio = usage_this_week / two_week_avg
if surge_ratio >= SURGE_THRESHOLD:  # default: 2.0
    surges.append(row)
```

### PII Tokenization (Day 2)
Real names, emails, and workspace identifiers are replaced with
`__TOKEN__` placeholders before any data is transmitted to AI.
Real values are restored locally after AI responds.
Gemini never sees real PII at any point.

**Why `__TOKEN__` format?**
First attempt used `{{WORKSPACE}}` — Gemini reformatted curly
braces and restore failed silently. Double underscores are
preserved reliably by AI models. Production systems use UUIDs
for guaranteed uniqueness.

**Four PII protection methods:**
- **Tokenization** — reversible placeholder. Use when you need
  real values back.
- **Anonymization** — permanent removal. Use for analytics where
  identity is never needed.
- **Pseudonymization** — consistent fake ID. Use for longitudinal
  analysis without identity.
- **Redaction** — remove entirely. Use when field adds no value.

### One-Call-Per-Row vs Batch
This pipeline uses one API call per flagged resource.
Each alert requires focused, isolated reasoning.
Batch processing is appropriate for high-volume classification
tasks (1000+ records) where cross-contamination risk is managed.

### Human-in-the-Loop Approval (Day 3)
The pipeline sends a formatted HTML digest email to the operator.
The operator reviews each alert, edits if needed, and forwards
to the resource owner manually.

**Why email-based approval over web server or terminal:**
- Works from any device including mobile
- No web server security risks
- No ngrok exposure to public internet
- No terminal commands required
- Edit-before-send is natural — just modify the email body
- Cancel is natural — just delete the email
- No time pressure — approve whenever you're ready

---

## What's Been Built

| Day | Feature | Status |
|-----|---------|--------|
| Day 1 | Surge detection algorithm | ✅ Complete |
| Day 1 | AI email drafting with Gemini | ✅ Complete |
| Day 1 | Secure API key management (.env) | ✅ Complete |
| Day 1 | Git version control | ✅ Complete |
| Day 2 | PII tokenization | ✅ Complete |
| Day 2 | First name extraction from email | ✅ Complete |
| Day 2 | Token restoration after AI response | ✅ Complete |
| Day 3 | HTML email delivery via Gmail SMTP | ✅ Complete |
| Day 3 | Markdown to HTML conversion | ✅ Complete |
| Day 3 | Pre-addressed operator review emails | ✅ Complete |
| Day 3 | TLS encrypted sending via SMTP_SSL | ✅ Complete |
---

## Roadmap

| Day | Feature | New skill |
|-----|---------|-----------|
| Day 3 | HTML digest email via Gmail SMTP | Python email delivery |
| Day 3 | Pre-addressed per-alert emails for forwarding | HTML email formatting |
| Day 4 | Approval logging — audit trail of what was sent | JSON state management |
| Day 4 | Separate output file per workspace | File organization |
| Phase 2 | Live data source connection | API or DB integration |
| Phase 2 | Scheduled automatic runs | Cron jobs or task scheduler |
| Phase 2 | Batch API for high-volume runs | Anthropic/Gemini Batch API |

---

## Email Setup

**Sending address:** Dedicated Gmail account for Automating Min
pipeline outputs. Stored in .env — never committed to Git.

**Setup required for Day 3:**
1. Create dedicated Gmail account for pipeline sending
2. Enable 2-factor authentication
3. Generate Gmail App Password for Python SMTP
4. Add to .env as GMAIL_APP_PASSWORD
5. Add sending address to .env as GMAIL_SENDER

---

## Switching AI Providers

The script is designed to swap AI providers with minimal changes.
To switch from Gemini to Claude (Anthropic):

1. `pip install anthropic`
2. Add `ANTHROPIC_API_KEY` to `.env`
3. Replace the AI call in `generate_alert_email()` with:

```python
import anthropic
client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
message = client.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=1024,
    messages=[{"role": "user", "content": prompt}]
)
return message.content[0].text
```

---

## Security Practices

- API keys stored in `.env` — never hardcoded
- `.env` excluded from Git via `.gitignore`
- PII tokenized before external transmission
- Synthetic data used throughout — no real company data
- Human review required before any email is sent
- outputs/ folder gitignored — generated content stays local
- Dedicated Gmail account for sending — separate from personal
- Gmail App Password used — not main account password
- Operational email address stored in `.env` — not in README

---

## Architectural Decisions Log

This section documents key decisions and why they were made.
Useful for interviews and LinkedIn posts.

**Why one-call-per-row instead of batch?**
Each alert is a personalized communication requiring focused
reasoning. Batching risks cross-contamination between cases.
At weekly surge report scale (under 30 items) the tradeoff
is clear.

**Why `__TOKEN__` format for PII?**
`{{WORKSPACE}}` was reformatted by Gemini and restore failed.
Double underscores are preserved reliably. Production systems
use UUIDs for guaranteed uniqueness.

**Why email-based approval instead of web server?**
Web server requires Flask and ngrok — ngrok exposes laptop to
public internet with no authentication on free tier. Email
approval works from any device, requires no infrastructure,
has no security exposure, and supports edit-before-send and
cancel naturally through normal email behavior.

**Why a dedicated Gmail instead of personal email?**
Security — App Password scoped to one account. Professionalism
— operational identity separate from personal. Portfolio —
dedicated sending identity for all Automating Min projects.
Actual address stored in .env — never in README or code.

**Security layers in the pipeline — three distinct risks addressed:**

1. **AI transmission risk** — PII tokenization ensures real names
   and emails never reach Gemini. AI only sees __TOKEN__ placeholders.

2. **Data in transit risk** — SMTP_SSL on port 465 encrypts the
   connection between the script and Gmail servers. Same TLS standard
   used by enterprise email infrastructure globally.

3. **Human error risk** — operator review before forwarding. Nothing
   reaches the owner without deliberate human action.

**Current limitations (acceptable for this stage):**
- Gmail is not end-to-end encrypted — Google can read content.
  Acceptable for operational alerts. Not acceptable for HIPAA,
  financial account numbers, or government IDs.
- No SPF/DKIM email authentication — requires a custom domain.
  Future upgrade when Automating Min has its own domain.
- No email audit log — planned for Day 4.

**What enterprises add beyond this:**
- DLP scanning on outbound emails (Microsoft 365 / Google Workspace)
- Custom domain with SPF/DKIM/DMARC records
- Email audit trail with retention policies

---

## LinkedIn Series

Each build phase is documented publicly on LinkedIn under
**Automating Min**:

- Day 1: Built the surge detection and AI email drafting pipeline
- Day 2: Added PII tokenization — real values never transmitted to AI
- Day 3: HTML email delivery with human approval workflow and security analysis

---

## About This Project

**Min Chan** — Business and Data Analytics professional, Austin TX.
MS Business Analytics, UT Dallas (Scholar of Distinction, GPA 3.9).

Background: Power BI, Power Automate, Python, SQL, Microsoft
Copilot, enterprise-scale data pipelines and governance.

Currently building AI automation skills in public through the
**Automating Min** series — documenting every step including what
breaks, what I question, and what I'd do differently.

---

*Built with Python + Google Gemini API + a lot of good questions.*