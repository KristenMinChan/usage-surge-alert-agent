# usage-surge-alert-agent

Detects usage surges in a CSV, drafts alert emails with Gemini, and sends them
to the operator inbox for human review and forwarding. PII is tokenized before
the model call and restored locally.

## Before working on this repo

Read `HARDENING_BACKLOG.md` first. It records an agreed, not-yet-started plan to
add the production hardening layer — verification, error handling, idempotency,
logging, escaping — starting with a live silent-failure bug in `restore_pii`.
Pick up from there rather than re-deriving it.
