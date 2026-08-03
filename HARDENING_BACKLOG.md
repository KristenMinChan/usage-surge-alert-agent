# Hardening Backlog

Captured 2026-08-03 from a code review. **Nothing here is implemented yet.**
This is the plan for the next working session.

Framing: the architecture is not the problem. Separation of concerns
(detection / generation / rendering / delivery / persistence), single-purpose
functions, secrets in env vars, the div-by-zero guard in `detect_surges`, the
local backup written before the send, and the tokenize → send → restore-locally
PII pattern are all sound. What is missing — completely and consistently — is
the **production hardening layer**: verification, error handling, idempotency,
observability, and escaping.

---

## 1. `restore_pii` fails silently — live bug, highest priority

`alert_agent.py:80-83`

```python
def restore_pii(text, pii_map):
    for token, real_value in pii_map.items():
        text = text.replace(token, real_value)
    return text
```

`str.replace` is a no-op when the token is absent. Nothing verifies the model
actually emitted the placeholders. Failure modes:

- Gemini paraphrases the greeting instead of emitting `__OWNER_FIRST_NAME__`
  → email goes out with no name, or the model's invented name.
- Gemini emits a malformed token (`__OWNER_FIRSTNAME__`, `**__WORKSPACE__**`
  after bolding) → a raw `__...__` string ships in the email body.
- Gemini hallucinates a plausible-looking real name → wrong person addressed.

**Fix (~5 lines), after generation and before anything else:**

1. Assert every key in `pii_map` was present in the model output and replaced.
2. Regex-scan the restored output for any leftover `__.*?__`.
3. Fail loudly. Do not send.

**Why this matters beyond the bug:** that five-line check *is* an eval. An eval
is the habit of not trusting output you didn't verify. The design instinct here
was excellent; the verification instinct never fired. That is the whole gap,
and it repeats in every item below.

---

## 2. No error handling anywhere

There is no `try`/`except` in the file.

- `alert_agent.py:314-323` generates **all** emails, then sends. If the Gemini
  call dies on email 4 of 10, the run dies and three completed generations are
  lost.
- No retry, no backoff.

Known failure modes of `client.models.generate_content` (`alert_agent.py:179`)
worth handling explicitly — this is the package knowledge that actually
matters, not library internals:

- rate limiting (429)
- timeouts
- a safety-blocked response, which comes back with **no usable `.text`**

Also unguarded: `detect_surges` (`alert_agent.py:126-141`) will raise on a
malformed CSV row — bad float, missing column — and take down the whole run.
And SMTP connect/login/send (`alert_agent.py:268-275`).

---

## 3. No idempotency

Run it twice, send duplicate alerts. Nothing records what has already gone out.
Needs a sent-ledger keyed on something stable (resource + period), checked
before send and written after.

---

## 4. No logging or observability

`print()` only. No run ID, no structured record of what was generated and what
was sent, no way to reconstruct a bad run after the fact.

---

## 5. Injection / escaping

- `formatted_body` is interpolated into HTML unescaped (`alert_agent.py:235`),
  as are the row fields in the banner and metadata block
  (`alert_agent.py:203`, `213-226`).
- Non-tokenized fields go into the prompt raw (`alert_agent.py:160-166`:
  `item_kind` and the numeric fields).

Low risk with a self-authored CSV. High risk the moment the input is text
someone else wrote.

---

## 6. Smaller

- `extract_first_name` (`alert_agent.py:59-62`) assumes a `first.last@` local
  part. Anything else produces a wrong greeting — and per item 1, nothing
  currently catches it.
- Tokenization covers `owner_email`, `workspace`, `item_name` only.

---

## Definition of done

Harden `alert_agent.py` until it survives, without human intervention and
without sending anything wrong:

- [ ] a Gemini outage / rate-limit / safety-block
- [ ] a malformed CSV row
- [ ] a non-compliant model response (missing or mangled placeholders)
- [ ] being run twice

Then write it up. "I found a PII restoration bug in my own agent, and here is
the class of failure it represents" is a better post — and a better interview
story — than a certificate.

---

## Open question from the review, not yet answered

When this was originally built: how much was written from scratch versus
reviewed and corrected? The answer changes whether the next phase is *learning*
the discipline layer or just *installing* the habit. Worth answering before
starting the work above.
