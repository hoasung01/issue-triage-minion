# Status

- Project: Issue Triage Minion
- Version: 0.1.0 (Hackathon #5 submission bundle, prepared 2026-12-14)
- SDK: OpenMinion 0.1 Python SDK, pinned `openminion==0.1.26`
- Source repository: https://github.com/hoasung01/issue-triage-minion
- License: MIT

## Verified so far

- SDK installs cleanly; public imports resolve (tested 2026-12-12).
- Docs quickstart runs end to end with the echo provider.
- `openminion doctor --check-turn` passes (0 critical, 1 warning).
- Missing-provider-key failure is fast and clear (`PROVIDER_ERROR`).

## Verified 2026-12-16/17 (checkpoint)

- Pollinations zero-key route is broken server-side (400 invalid model,
  rechecked once 2026-12-17). Working route: Groq free tier,
  `qwen/qwen3.8-27b`, `forced_tools=["get_issue"]`.
- The agent repeatedly triaged sample issue #42 correctly (bug, P1,
  backoff + resume). Output format varies (JSON, renamed keys, prose,
  truncated); `triage_agent.py` now repairs those locally into a
  validated `TriageVerdict`. Free-tier TPM caps + OpenMinion's
  classifier/closure calls still make some turns fail mid-flight —
  see docs/BUILDING_BLOCKS_TESTED.md findings 8-10.

## Still pending before submission (deadline 2026-12-19 14:59 VN)

- One clean end-to-end run captured for the demo (retry spaced out;
  each attempt is ~1 minute with provider backoff).
- Demo video (1–5 minutes) of that real run, saved under `docs/demo/`.
- PR to cortensor/community-projects + DoraHacks submission
  (maintainer approval first); final format re-check at PR time.
