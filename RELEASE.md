# Release

## v0.1.0 — Cortensor Hackathon #5

First submission bundle for `apps/issue-triage-minion/` in
cortensor/community-projects.

- Issue triage agent on the OpenMinion 0.1 Python SDK
  (`openminion==0.1.26`): two `READ_ONLY`, idempotent tools
  (`list_issues`, `get_issue`), structured `TriageVerdict` output
  (category, priority P0–P3, labels, assignee, next action, confidence),
  one shared `session_id` per run.
- Sample set: 5 issues shaped on a real repo (hoasung01/tailscout),
  plus read-only live listing via `gh issue list`.
- Notes: `docs/SDK_WORKFLOW.md`, `docs/BUILDING_BLOCKS_TESTED.md`,
  `docs/WHAT_WE_LEARNED.md`.
- Demo video: `docs/demo/` (recorded from the real model-backed run;
  see STATUS.md for what is still pending at bundle-prep time).
- License: MIT.
