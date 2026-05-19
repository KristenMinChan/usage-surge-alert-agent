# Usage Surge Alert Agent
### Automating Min — Project 1

A Python-based AI automation pipeline that detects sudden resource 
usage surges and generates personalized, contextual alert emails 
for each resource owner — automatically.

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
for each owner — ready for human review before sending.

The key insight: AI-generated emails are fundamentally different from 
templates. A template says "your usage is high." AI says "your Audit 
Trail Dataflow consumed 4,900 units this week — 10x your normal 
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
Human review (surge_alerts.txt)
↓
Alert sent manually by operator

**Design principles:**
- Human in the loop — always. No automated sending without approval.
- PII never leaves the local environment.
- One API call per record — not batch — for isolated, focused reasoning.
- Synthetic data only — no real company data ever used.

---

## Tech Stack

- **Python 3.9**
- **Google Gemini API** (free tier) — `gemini-2.5-flash`
- **google-genai** — Gemini SDK
- **python-dotenv** — secure API key management
- **Git** — version control with clean commit history

---

## Project Structure
AI Project - Automating Min/
├── .env                    ← API keys (gitignored, never committed)
├── .gitignore              ← protects .env, .idea, .DS_Store, outputs
├── alert_agent.py          ← main script
├── data/
│   └── capacity_data.csv  ← synthetic usage data (8 workspaces)
├── outputs/
│   └── surge_alerts.txt   ← generated alert emails (gitignored)
└── README.md               ← this file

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
Real names, emails, and identifiers are replaced with 
`__TOKEN__` placeholders before any data is transmitted to AI.
Real values are restored locally after AI responds.
Gemini never sees real PII at any point.

**Why `__TOKEN__` format?**
First attempt used `{{WORKSPACE}}` — Gemini reformatted curly 
braces and restore failed silently. Double underscores are 
preserved reliably by AI models. Enterprise systems use UUIDs 
for guaranteed uniqueness.

**Four PII protection methods (know the difference):**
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

---

## Roadmap

| Phase | Feature | Status |
|-------|---------|--------|
| Day 3 | Google Drive export of alert emails | Planned |
| Day 3 | Separate output file per workspace | Planned |
| Phase 2 | Live data source connection | Future |
| Phase 2 | Scheduled automatic runs | Future |
| Phase 2 | Slack or email approval workflow | Future |
| Phase 2 | Batch API for high-volume runs | Future |

---

## Switching AI Providers

The script is designed to swap AI providers with minimal changes.
To switch from Gemini to Claude (Anthropic):

1. `pip install anthropic`
2. Add `ANTHROPIC_API_KEY` to `.env`
3. Replace `generate_alert_email()` AI section with:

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

---

## LinkedIn Series

Each build phase is documented publicly on LinkedIn under 
**Automating Min**:

- Day 1: Built the surge detection and AI email drafting pipeline
- Day 2: Added PII tokenization — real values never transmitted to AI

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