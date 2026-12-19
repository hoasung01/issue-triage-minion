# Issue Triage Minion

A small, working AI agent that triages GitHub issues — built with the
**OpenMinion 0.1 Python SDK** for **Cortensor Hackathon #5**.

It reads open issues, classifies each one, and returns a structured
triage verdict: category, priority (P0–P3), suggested labels, suggested
assignee, and a concrete next action. All tools are `READ_ONLY` and
idempotent, so triage never writes anything to a repo by itself.

## Demo workflow (one useful, repeatable workflow)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1. Point OpenMinion at a real model provider
openminion config init --provider openai --force
export OPENAI_API_KEY=...        # or ANTHROPIC_API_KEY with --provider anthropic
openminion doctor --check-turn   # verify the provider works

# 2. Triage one issue (the verified demo path; one tool call, one verdict)
python triage_agent.py --issue 42

# 3. Triage the full bundled sample queue, spaced for free-tier limits
TRIAGE_DELAY_SECONDS=45 python triage_agent.py
# Free-tier fallback with fewer provider calls per issue:
python triage_agent.py --issue 42 --no-tools

# 4. List live open issues from a repo (read-only, needs `gh`)
python triage_agent.py --live hoasung01/tailscout
```

Example output (structured `TriageVerdict`, one per issue):

```json
{
  "issue_number": 42,
  "category": "bug",
  "priority": "P1",
  "summary": "Pool scan hits CoinGecko 429s and retries without backoff.",
  "suggested_labels": ["bug"],
  "suggested_assignee": "unassigned",
  "next_action": "Add exponential backoff and resume after the rate-limit window.",
  "confidence": 0.9
}
```

## How the OpenMinion SDK is used

- `Agent` from `openminion`, with decorated READ_ONLY tools
  (`list_issues`, `get_issue`); a triage run registers only `get_issue`,
  because OpenMinion 0.1.26 injects a large internal schema into every
  tool and extra tools burn free-tier token-per-minute quota.
- `forced_tools=["get_issue"]` so the demo turn exercises a real tool call.
- The verdict is validated locally against the Pydantic `TriageVerdict`
  model. `output_type=` is deliberately not used: OpenMinion turns it
  into a `submit_output` tool whose schema Groq's strict validation
  rejects (see docs/BUILDING_BLOCKS_TESTED.md finding 8). A local repair
  layer salvages near-JSON, renamed keys, truncated JSON and labelled
  prose into a validated verdict without another model call.
- One explicit `session_id` (`issue-triage-demo`) for the whole triage run,
  so follow-up questions keep continuity.
- `ProviderError` / `TurnTimeoutError` / `AgentOutputValidationError` are
  caught and reported per issue instead of crashing the run.

See [BUILDING_BLOCKS_TESTED.md](docs/BUILDING_BLOCKS_TESTED.md) for what was
tested and what broke, and [WHAT_WE_LEARNED.md](docs/WHAT_WE_LEARNED.md) for
product feedback to the OpenMinion team.

## Files

| File | What it is |
|---|---|
| `triage_agent.py` | The agent: tools, instructions, structured verdicts, CLI |
| `examples/quickstart.py` | The docs quickstart, verbatim — run it to verify the SDK |
| `examples/sample_issues.json` | 5 sample issues shaped on a real repo (tailscout) |
| `requirements.txt` | `openminion==0.1.26`, `pydantic>=2.0` |
| `docs/BUILDING_BLOCKS_TESTED.md` | Building blocks tested |
| `docs/WHAT_WE_LEARNED.md` | Findings + feedback for the OpenMinion team |

## Status

Verified 2026-12-16/17 on Groq free tier (`qwen/qwen3.8-27b`): the agent
repeatedly triaged sample issue #42 correctly (bug, P1, backoff + resume)
through a real `get_issue` tool call. Output format varies by run, so
`triage_agent.py` repairs and validates it locally. See STATUS.md for
what remains before submission.

## License

MIT. Sample issues are synthetic, shaped on public issue text patterns.
