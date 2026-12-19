# Demo

The 1-5 minute demo video of the real model-backed triage run goes in
this folder before submission (deadline 2026-12-19 14:59 VN).

Shot list (single-issue path first; it is the verified one and fits
free-tier token-per-minute limits):

1. `pip install -r requirements.txt` + `openminion doctor --check-turn`
2. `python triage_agent.py --issue 42` - one verdict, `get_issue` tool
   call visible, structured JSON out (bug, P1, backoff + resume)
3. Show `docs/BUILDING_BLOCKS_TESTED.md` findings 8-10 briefly: what
   broke (structured output vs Groq strict validation, one turn = many
   provider calls) and the local repair workaround
4. Optional, only if quota allows: `TRIAGE_DELAY_SECONDS=45 python
   triage_agent.py` for the full sample queue. Do not block the video
   on this; free-tier TPM can kill a multi-issue run mid-turn.
