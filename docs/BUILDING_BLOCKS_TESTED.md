# Building Blocks Tested

Cortensor Hackathon #5 submission notes — Issue Triage Minion.
SDK: `openminion==0.1.26` (docs describe 0.1.25; installed release is 0.1.26).
Tested 2026-12-12 on Python 3.12, Linux.

## Tested and working

- **Install** — `pip install openminion` installs cleanly; `openminion --version`
  reports 0.1.26. Public imports from the quickstart
  (`Agent, ProviderError, TurnTimeoutError, tool`,
  `openminion.api.RuntimeTurnHandle, TurnResponse`) all resolve.
- **Config init (non-interactive)** — `openminion config init --provider openai --force`
  and `--provider echo --force` both write a valid `.openminion/agents.json`.
  The generated config picks up the provider key from its env var
  (`OPENAI_API_KEY`), no secret is written into the file.
- **Echo provider quickstart** — the docs quickstart (`examples/quickstart.py`)
  runs end to end with the echo provider and returns
  `openminion: Check order A-104`, `session=hackathon-demo`.
  This proves config, storage, session handling and the local runtime.
- **Doctor** — `openminion doctor --check-turn` passes (0 critical, 1 warning;
  the warning is about untrusted-content boundary posture, see below).
- **Tool definition** — `@tool(min_scope="READ_ONLY", idempotent=True)` decorates
  plain Python functions; the agent registers them for the run only.
- **Structured output plumbing** — `output_type=TriageVerdict` is accepted and
  `AgentOutputValidationError.raw_text` is surfaced when the model output does
  not validate (observed with the echo provider, which returns plain text).

## Real model-backed run (2026-12-16/17, Groq free tier)

- **Real triage works, format is the fight.** With a free Groq key
  (provider `groq`, model `qwen/qwen3.8-27b`, `forced_tools=["get_issue"]`)
  the agent repeatedly triaged sample issue #42 correctly — bug, P1,
  "add exponential backoff + resume" — across many runs on 2026-12-16/17.
  What failed was getting that verdict out in a machine-readable shape
  (see findings 8-10). A local output-repair layer in `triage_agent.py`
  now salvages near-JSON, renamed keys, truncated JSON and labelled
  prose into a validated `TriageVerdict` without another model call.
- **Tool-call selection** — qwen calls `get_issue` reliably when forced;
  `openai/gpt-oss-20b`/`120b` would not call it (2026-12-16).
- **Sessions** — explicit `session_id` per run works; memory and
  self-improvement were disabled for the free-tier runs to save tokens.

## What broke / rough edges

1. **`openminion setup --no-chat` hangs** — run non-interactively it blocks
   indefinitely with no output (waited >2 minutes, had to SIGTERM it).
   It appears to wait for interactive input despite `--no-chat`.
   Workaround: `openminion config init --provider <name> --force` works
   fully non-interactively. `setup` should either fail fast without a TTY
   or honour `--no-chat` end to end.
2. **Echo provider cannot prove tool use** — documented behaviour, but the
   triage run against echo "fails validation" with the echo text as raw
   output. That is the correct failure mode, but a first-time builder can
   mistake it for a bug in their agent. A short note in the quickstart
   ("echo returns plain text; structured output needs a real model") would help.
3. **Docs pin 0.1.25, PyPI serves 0.1.26** — harmless, but the quickstart
   version check (`openminion==0.1.25`) conflicts with the installed release.
   Pinning `openminion==0.1.26` works with the same public API.
4. **Doctor warning: untrusted-content boundary posture** — `doctor` warns
   that external content surfaces are enabled and need explicit boundary
   wrappers before model/tool execution. For a triage agent that feeds
   untrusted GitHub issue text to a model, the docs do not yet show the
   recommended wrapper pattern in the quickstart path.

5. **IPv6 `[::1]` in `NO_PROXY` kills the HTTP layer (2026-12-16)** — with
   `NO_PROXY` containing a bracketed IPv6 entry, the first real-model run
   died before any request with `Invalid port: ':1]'`. The error names
   neither `NO_PROXY` nor the offending entry, so it reads like a provider
   or endpoint failure. Workaround in `triage_agent.py`: strip bracketed
   entries from `NO_PROXY`/`no_proxy` before importing the SDK. Suggestion:
   parse proxy env defensively, or include the variable name in the error.
6. **Zero-key OpenAI-compatible endpoint can be catalogued but broken
   (2026-12-16)** — Pollinations anonymous tier
   (`https://text.pollinations.ai/openai`) listed exactly one model,
   `openai-fast`, in `GET /openai/models`, yet every inference call
   (chat/completions and plain-text GET, model `openai-fast` and alias
   `openai`) returned `400 Invalid model or alias:
   "openai/gpt-6-luna:classic"`, after one `402 FREE_LIMIT` (1 reply /
   45s). Lesson for builders: a models catalogue proves nothing; pretest
   one real completion before wiring an agent to a free endpoint, and keep
   a hosted-key fallback config ready. This is an endpoint failure, not an
   OpenMinion failure — the SDK surfaced it cleanly once the request was
   allowed out.
7. **Shipped Groq preset points at a retired free model** — the generated
   config's `groq` provider defaults to `llama-3.3-70b-versatile`, which
   Groq moved to Enterprise-only on 2026-08-16; free-plan builders get a
   model error on first run. `openai/gpt-oss-20b` / `openai/gpt-oss-120b`
   are the current free replacements. Preset defaults need a freshness
   check, or a note in the quickstart.

## Not tested

- Cortensor Portal / Gemma4 (optional; no access, no penalty per the rules).
- `Handoff` / `subagent` delegation, `run_stream`, `APIRuntime` direct use.
- Live GitHub mode (`--live` lists issues via `gh`, read-only; model triage
  of live issues is the same code path as the sample set).

8. **Structured output (`output_type`) breaks against Groq strict tool
   validation (2026-12-17)** — OpenMinion turns `output_type` into a
   `submit_output` tool; Groq rejected its schema with
   `additionalProperties 'summary', 'confidence' not allowed`, and the
   SDK's retry loop then burned the whole free-tier tokens-per-minute
   budget. The same `submit_output` name is also used by internal
   intent/memory calls, whose schemas the model kept confusing with the
   verdict schema. Workaround: drop `output_type`, ask for JSON text,
   parse + validate locally. Suggestion: namespace internal tools, and
   test `output_type` against strict-validation providers.
9. **One turn is many provider calls; free tiers die mid-turn
   (2026-12-17)** — a single triage turn makes an intent-classifier
   call, the main call (~3.3k input tokens), tool-result call and a
   closure-judge call. Groq free limits (qwen: 7000 input TPM, 1000
   output TPM; gpt-oss-20b: 8000 TPM) are exhausted mid-turn, and the
   closure judge then fails the whole turn ("closure judgment
   unavailable; turn marked unverified") even though the verdict was
   already produced. OpenMinion also sends no `max_tokens`, so Groq
   rejects requests as "too large" against the output-TPM cap.
   Workarounds that helped: `complex_request_plan_policy: "off"`,
   memory/self-improvement off, one tool only, a local proxy that
   clamps/sets `max_tokens` and honours Groq's "try again in Xs"
   backoff instead of returning 429 into the SDK's burst retries.
   Suggestion: a documented "small/free provider" profile that trims
   classifier + closure calls, and honouring provider retry-after.
10. **Pollinations zero-key still broken (rechecked 2026-12-17)** — one
    pretest call, same `400 Invalid model or alias:
    "openai/gpt-6-luna:classic"`. The Groq free route above is the
    working path; no paid key is needed.
