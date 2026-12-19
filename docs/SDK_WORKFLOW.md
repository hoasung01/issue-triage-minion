# SDK Workflow

How Issue Triage Minion uses the OpenMinion 0.1 Python SDK
(`openminion==0.1.26`) — Cortensor Hackathon #5.

## The one workflow

Triage a queue of GitHub issues into structured, actionable verdicts.
For each issue the agent reads it with a tool, then returns one typed
`TriageVerdict`: category, priority (P0–P3), one-sentence summary,
suggested labels, suggested assignee, concrete next action, confidence.

## SDK pieces used, and why

- **`Agent` + `agent.run(...)`** — the whole runtime loop. Instructions
  carry the priority rules (crashes/data loss = P0, main-workflow bugs
  = P1, features/docs = P2, questions = P3) and a hard rule: never
  invent labels, assignees or facts that are not in the issue.
- **`@tool(min_scope="READ_ONLY", idempotent=True)`** — `list_issues`
  and `get_issue` are plain Python functions decorated as tools.
  Read-only by construction: triage can never write to a repo.
- **`forced_tools=["list_issues"]`** — makes the first turn exercise a
  tool deterministically, which is what the demo shows.
- **`output_type=TriageVerdict`** (Pydantic) — a triage verdict is only
  useful if it is typed. Validation failures surface as
  `AgentOutputValidationError` with `raw_text` kept, reported per issue
  instead of crashing the run.
- **`session_id="issue-triage-demo"`** — one explicit session for the
  whole run, so follow-up questions keep continuity.
- **Typed errors** — `ProviderError` and `TurnTimeoutError` are caught
  per issue; a missing provider key fails fast with a clear
  `PROVIDER_ERROR` (verified 2026-12-12).

## Model provider

Any OpenAI-compatible provider works. Two routes, in order:

1. Zero-key: `https://text.pollinations.ai/openai` (anonymous tier).
   Catalogue checked live 2026-12-14: one model, `openai-fast`
   (alias `openai`), `tools: true`. Anonymous limits apply (per-IP,
   small context) — keep the tool set to the two tools above, because
   OpenMinion 0.1.26 injects a `task_update` schema into every tool
   and small-context gateways can return HTTP 413.
2. Hosted key: `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` via
   `openminion config init --provider openai --force`, verified with
   `openminion doctor --check-turn`.

## Reproduce

```bash
cd apps/issue-triage-minion
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python triage_agent.py            # triage the sample set
.venv/bin/python triage_agent.py --issue 45 # one issue
.venv/bin/python examples/quickstart.py     # SDK wiring check (echo)
```
