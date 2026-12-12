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

## Tested, not yet proven (needs a real model key)

- **Real model-backed run** — no provider key (`OPENAI_API_KEY` /
  `ANTHROPIC_API_KEY`) is configured in this environment, so no real model
  turn has run yet. The OpenAI provider fails fast with a clear
  `PROVIDER_ERROR: ... API key is missing` message, which is good error
  behaviour. A real triage run is the next step once a key is available.
- **Tool-call selection by a real model** — `forced_tools` and model-chosen
  tool use are untested until the real-model run happens.
- **Sessions / memory across runs** — `session_id` continuity is configured
  but untested with a real model.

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

## Not tested

- Cortensor Portal / Gemma4 (optional; no access, no penalty per the rules).
- `Handoff` / `subagent` delegation, `run_stream`, `APIRuntime` direct use.
- Live GitHub mode (`--live` lists issues via `gh`, read-only; model triage
  of live issues is the same code path as the sample set).
