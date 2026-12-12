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

# 2. Triage the bundled sample issues (from a real repo's issue shapes)
python triage_agent.py

# 3. Triage one issue
python triage_agent.py --issue 45

# 4. List live open issues from a repo (read-only, needs `gh`)
python triage_agent.py --live hoasung01/tailscout
```

Example output (structured `TriageVerdict`, one per issue):

```json
{
  "issue_number": 45,
  "category": "bug",
  "priority": "P0",
  "summary": "Scout crashes with KeyError when a pool has no liquidity data.",
  "suggested_labels": ["bug"],
  "suggested_assignee": "unassigned",
  "next_action": "Guard score_pool against missing 'liquidity' and add a regression test.",
  "confidence": 0.9
}
```

## How the OpenMinion SDK is used

- `Agent` from `openminion`, with two decorated tools:
  `list_issues` and `get_issue` (`@tool(min_scope="READ_ONLY", idempotent=True)`).
- `forced_tools=["list_issues"]` so the first demo turn exercises a tool.
- `output_type=TriageVerdict` (Pydantic) for a validated verdict per issue.
- One explicit `session_id` (`issue-triage-demo`) for the whole triage run,
  so follow-up questions keep continuity.
- `ProviderError` / `TurnTimeoutError` / `AgentOutputValidationError` are
  caught and reported per issue instead of crashing the run.

See [BUILDING_BLOCKS_TESTED.md](BUILDING_BLOCKS_TESTED.md) for what was
tested and what broke, and [WHAT_WE_LEARNED.md](WHAT_WE_LEARNED.md) for
product feedback to the OpenMinion team.

## Files

| File | What it is |
|---|---|
| `triage_agent.py` | The agent: tools, instructions, structured verdicts, CLI |
| `examples/quickstart.py` | The docs quickstart, verbatim — run it to verify the SDK |
| `examples/sample_issues.json` | 5 sample issues shaped on a real repo (tailscout) |
| `requirements.txt` | `openminion==0.1.26`, `pydantic>=2.0` |
| `BUILDING_BLOCKS_TESTED.md` | Building blocks tested |
| `WHAT_WE_LEARNED.md` | Findings + feedback for the OpenMinion team |

## Status

Kickoff scaffold (2026-12-12). Verified: SDK installs, quickstart runs
with the echo provider, `doctor --check-turn` passes. A real model-backed
triage run still needs a provider key (`OPENAI_API_KEY` or
`ANTHROPIC_API_KEY`) — none is configured in this environment yet.

## License

MIT. Sample issues are synthetic, shaped on public issue text patterns.
