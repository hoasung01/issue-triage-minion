# What We Learned

Findings and product feedback from building Issue Triage Minion on
OpenMinion 0.1.26 (Cortensor Hackathon #5, kickoff 2026-12-12).

## What worked well

- The Python-first API is genuinely small: a decorated function becomes a
  tool, `Agent(...)` + `agent.run(...)` is the whole loop, and the
  context-manager closes the runtime cleanly. The quickstart got us from
  empty folder to a running agent in minutes.
- `forced_tools` is the right lever for a first demo — it makes the tool
  call deterministic while teaching the permission model.
- Structured output via a Pydantic model is the single most useful feature
  for this workflow: a triage verdict is only useful if it is typed
  (category, priority, labels, next action). Validation failures keeping
  `raw_text` on the exception is the correct design.
- `doctor --check-turn` and the echo provider give a credential-free way to
  verify wiring before spending model calls.
- Error messages are specific: a missing provider key fails fast with a
  clear `PROVIDER_ERROR` instead of a stack trace deep in the runtime.

## Feedback for the OpenMinion team

1. **Make `setup --no-chat` truly non-interactive.** It hangs waiting for
   input despite the flag (reproduced 2026-12-12, killed after >2 min).
   Headless/CI builders need a setup path that either completes or fails
   fast without a TTY. `config init --provider ... --force` already works
   — document it as the non-interactive path.
2. **Say in the quickstart that echo cannot prove tool use or structured
   output.** The docs say it, but only in a paragraph after the echo
   example; a builder running the triage-style example against echo sees
   a validation error and has to decide whether their code is wrong.
   One line next to the echo commands would prevent that confusion.
3. **Pin the docs to the released version.** The quickstart says 0.1.25
   while PyPI serves 0.1.26; keep the version in the docs and the
   `requirements.txt` snippet in sync on release day.
4. **Show the untrusted-content wrapper in the quickstart.** `doctor`
   warns about boundary posture, and a triage agent's entire input is
   untrusted third-party text (issue titles/bodies). A 5-line example of
   wrapping issue text before it reaches the model would turn a warning
   into a pattern builders copy.
5. **A one-command "run with your key" path.** `config init` + env var +
   `doctor` is three steps; a single `openminion quickstart --provider
   openai` that writes config, checks the key, and runs the example would
   cut first-run friction to one command.

6. **Ship a free-tier profile.** The brain loop's classifier, planning
   and closure-judge calls are invisible until a small provider's
   tokens-per-minute cap kills a turn that had already produced the
   right answer. A documented low-call profile (and sending
   `max_tokens`, honouring retry-after) would make the SDK usable on
   the free keys hackathon builders actually have.
7. **Namespace internal tools.** `submit_output` is used for structured
   output, intent classification and memory writes; models mix the
   schemas up and strict providers reject the calls. Distinct names
   would remove a whole class of failures.

## What this means for the project

The agent design is sound for the hackathon's scoring: one real workflow
(issue triage), meaningful SDK use (tools + sessions + structured
verdicts), and reproducible setup. On 2026-12-16/17 the real-model run
through Groq's free tier repeatedly produced the correct verdict for
sample issue #42; the remaining work is format robustness (local output
repair now covers near-JSON/prose variants), recording the demo video
of a successful run, and submitting. Scope is deliberately cut to this
one workflow.
