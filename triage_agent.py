"""Issue Triage Minion — a small, working OpenMinion 0.1 agent.

Workflow: read GitHub issues (from a local JSON file, or live from a repo),
classify each one, and return a structured triage verdict:
category, priority, suggested labels, suggested assignee, and next action.

Built for Cortensor Hackathon #5. The agent runs on the OpenMinion 0.1
Python SDK (`openminion==0.1.26`) and uses only READ_ONLY, idempotent
tools, so triage never writes anything to a repo by itself.

Usage:
    export OPENAI_API_KEY=...        # or ANTHROPIC_API_KEY
    python triage_agent.py                      # triage examples/sample_issues.json
    python triage_agent.py --issue 42           # triage one issue by number
    python triage_agent.py --live hoasung01/tailscout   # triage live GitHub issues
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

# OpenMinion's HTTP layer chokes on an IPv6 "[::1]" entry in NO_PROXY
# ("Invalid port: ':1]'", seen 2026-12-16). Drop bracketed entries before
# the SDK is imported; plain hostnames/IPs keep working as before.
for _var in ("NO_PROXY", "no_proxy"):
    if os.environ.get(_var):
        os.environ[_var] = ",".join(
            entry for entry in os.environ[_var].split(",")
            if entry.strip() and not entry.strip().startswith("[")
        )

from pydantic import BaseModel, Field

from openminion import Agent, AgentOutputValidationError, ProviderError, TurnTimeoutError, tool

SAMPLE_FILE = Path(__file__).parent / "examples" / "sample_issues.json"


class TriageVerdict(BaseModel):
    """Structured triage verdict for one issue."""

    issue_number: int
    category: str = Field(description="bug | feature | docs | question | chore")
    priority: str = Field(description="P0 (urgent) | P1 (high) | P2 (normal) | P3 (low)")
    summary: str = Field(description="One-sentence summary of the issue")
    suggested_labels: list[str] = Field(default_factory=list)
    suggested_assignee: str = Field(description="Maintainer handle, or 'unassigned'")
    next_action: str = Field(description="Concrete next step for the maintainer")
    confidence: float = Field(description="0.0-1.0, how sure the triage is")


def repair_verdict(raw_text: str, issue_number: int) -> TriageVerdict | None:
    """Salvage a near-JSON verdict without another model call.

    Free-tier models sometimes wrap the verdict in prose or a code fence,
    or return loose types (confidence as "85%", labels as one string).
    Extract the first JSON object, coerce those fields, and validate.
    Returns None when there is no usable JSON object at all.
    """
    decoder = json.JSONDecoder()
    data = None
    for match in re.finditer(r"\{", raw_text or ""):
        try:
            candidate, _ = decoder.raw_decode(raw_text[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict) and ("category" in candidate or "priority" in candidate):
            data = candidate
            break
    if data is None:
        # Truncated JSON (output-token cap): pull the fields that made it.
        text = raw_text or ""
        pri = re.search(r'"priority"\s*:\s*"(P[0-3])"', text)
        nxt = re.search(r'"(?:next_action|suggested_next_action)"\s*:\s*"([^"]+)', text)
        if pri and nxt:
            cat = re.search(r'"category"\s*:\s*"([a-z]+)"', text)
            summ = re.search(r'"(?:summary|reasoning|rationale)"\s*:\s*"([^"]+)', text)
            return TriageVerdict(
                issue_number=issue_number,
                category=cat.group(1) if cat else "bug",
                priority=pri.group(1),
                summary=(summ.group(1)[:300] if summ else "See next action."),
                suggested_labels=[],
                suggested_assignee="unassigned",
                next_action=nxt.group(1)[:500],
                confidence=0.7,
            )
        return _repair_prose_verdict(text, issue_number)
    # Alias keys models substitute despite exact-key instructions
    # (observed 2026-12-17: suggested_next_action, labels, rationale).
    if not data.get("next_action") and data.get("suggested_next_action"):
        data["next_action"] = data.pop("suggested_next_action")
    if not data.get("suggested_labels") and data.get("labels"):
        data["suggested_labels"] = data.pop("labels")
    if not data.get("summary") and data.get("rationale"):
        data["summary"] = str(data["rationale"])[:300]
    if not data.get("category"):
        text = f"{data.get('summary', '')} {data.get('rationale', '')}".lower()
        data["category"] = next(
            (c for c in ("bug", "feature", "docs", "question", "chore") if c in text),
            "question",
        )
    data.setdefault("issue_number", issue_number)
    category = str(data.get("category", "")).strip().lower()
    data["category"] = next(
        (c for c in ("bug", "feature", "docs", "question", "chore") if c in category),
        category or "question",
    )
    priority = re.search(r"P[0-3]", str(data.get("priority", "")).upper())
    data["priority"] = priority.group(0) if priority else "P2"
    labels = data.get("suggested_labels") or []
    if isinstance(labels, str):
        labels = [part.strip() for part in re.split(r"[,;]", labels) if part.strip()]
    data["suggested_labels"] = [str(label) for label in labels]
    data.setdefault("suggested_assignee", "unassigned")
    confidence = data.get("confidence", 0.7)
    if isinstance(confidence, str):
        number = re.search(r"[\d.]+", confidence)
        confidence = float(number.group(0)) if number else 0.5
    confidence = float(confidence)
    if confidence > 1:  # model answered in percent
        confidence /= 100
    data["confidence"] = min(max(confidence, 0.0), 1.0)
    if not data.get("next_action"):
        return None
    if not data.get("summary"):
        data["summary"] = f"Issue #{issue_number} triaged as {data['category']} {data['priority']} (see next action)."
    try:
        return TriageVerdict(**data)
    except Exception:  # noqa: BLE001 - any validation failure means no salvage
        return None


def _repair_prose_verdict(raw_text: str, issue_number: int) -> TriageVerdict | None:
    """Salvage a markdown-prose verdict (model ignores JSON-only rules).

    Observed 2026-12-17: qwen via OpenMinion returns a correct triage as
    formatted prose ("**Priority:** P1", "**Next action:** ...") despite
    explicit JSON-only instructions. Parse those labelled fields; refuse
    when priority or next action cannot be found.
    """
    priority = re.search(r"Priority[:\s*]*(P[0-3])", raw_text, re.IGNORECASE)
    next_action = re.search(
        r"(?:Next action|next_action|Recommended fix direction|Recommended fix|Fix direction)[:\s*]*\n?\s*(.+)",
        raw_text, re.IGNORECASE,
    )
    if not priority or not next_action:
        return None
    labels_match = re.search(r"Labels?[:\s*]*(.+)", raw_text, re.IGNORECASE)
    labels = re.findall(r"`([a-z][a-z0-9-]*)`", labels_match.group(1)) if labels_match else []
    if not labels and labels_match:
        labels = [w for w in re.findall(r"[a-z][a-z0-9-]*", labels_match.group(1).lower())
                  if w in ("bug", "enhancement", "documentation", "question")]
    lowered = raw_text.lower()
    category = next(
        (c for c in ("bug", "feature", "docs", "question", "chore") if c in lowered),
        "question",
    )
    rationale = re.search(r"(?:Rationale|Reasoning)[:\s*]*(.+)", raw_text, re.IGNORECASE)
    summary = (rationale.group(1).strip() if rationale else raw_text.strip().splitlines()[0])[:300]
    return TriageVerdict(
        issue_number=issue_number,
        category=category,
        priority=priority.group(1),
        summary=summary,
        suggested_labels=labels,
        suggested_assignee="unassigned",
        next_action=next_action.group(1).strip()[:500],
        confidence=0.7,
    )


def load_sample_issues() -> list[dict]:
    with open(SAMPLE_FILE, encoding="utf-8") as fh:
        return json.load(fh)["issues"]


def load_live_issues(repo: str, limit: int = 10) -> list[dict]:
    """Read open issues from a public repo via the GitHub CLI (read-only)."""
    out = subprocess.run(
        ["gh", "issue", "list", "--repo", repo, "--limit", str(limit),
         "--json", "number,title,body,labels,author"],
        capture_output=True, text=True, check=True, timeout=60,
    )
    issues = json.loads(out.stdout)
    return [{
        "number": i["number"],
        "title": i["title"],
        "body": i.get("body") or "",
        "labels": [label["name"] for label in i.get("labels", [])],
        "author": i["author"]["login"],
    } for i in issues]


@tool(min_scope="READ_ONLY", idempotent=True)
def get_issue(issue_number: int) -> str:
    """Return the title, body and labels of one issue by number."""
    for issue in load_sample_issues():
        if issue["number"] == issue_number:
            return json.dumps(issue, ensure_ascii=False)
    return f"no issue #{issue_number} in the sample set"


@tool(min_scope="READ_ONLY", idempotent=True)
def list_issues() -> str:
    """Return the numbers and titles of all open issues in the triage queue."""
    lines = [f"#{i['number']}: {i['title']}" for i in load_sample_issues()]
    return "\n".join(lines)


INSTRUCTIONS = (
    "You are an issue triage assistant for a small open-source repo. "
    "Use list_issues and get_issue to read the issues, then return one "
    "TriageVerdict per issue as structured output. "
    "Priority rules: crashes and data loss are P0; bugs blocking a main "
    "workflow are P1; feature requests and docs fixes are P2 unless a "
    "maintainer already promised them; questions are P3. "
    "Never invent labels, assignees or facts that are not in the issue. "
    "If the issue text is unclear, say so in next_action. "
    "Never ask clarifying questions and never call clarify; always call "
    "get_issue for the issue number first, then return the verdict. "
    "Do not call submit_output, memory, task_update or any other internal "
    "tool; the only tool you may call is get_issue. "
    "Your final answer must be ONLY a JSON object with exactly these keys: "
    "issue_number, category, priority, summary, suggested_labels, "
    "suggested_assignee, next_action, confidence. No prose, no markdown, "
    "no code fences."
)


def triage(issue_numbers: list[int] | None, session_id: str,
           use_tools: bool = True) -> list[TriageVerdict]:
    """Run one OpenMinion session and return a verdict per issue.

    Tool mode (default) lets the model call get_issue. No-tools mode
    embeds the issue in the prompt: one provider call per issue instead
    of a tool loop, which is what fits free-tier tokens-per-minute
    limits (a tool-mode turn on Groq free died mid-turn with 429 TPM
    on 2026-12-17, after several large-prompt calls).
    """
    numbers = issue_numbers or [i["number"] for i in load_sample_issues()]
    issues = {i["number"]: i for i in load_sample_issues()}
    verdicts: list[TriageVerdict] = []
    with Agent(
        instructions=INSTRUCTIONS,
        # One tool only: OpenMinion 0.1.26 injects a large task_update
        # schema into every tool, so each extra tool inflates the prompt
        # and burns free-tier input-token-per-minute quota (429s seen
        # 2026-12-16/17). get_issue is the only tool this workflow needs.
        tools=[get_issue] if use_tools else [],
        forced_tools=["get_issue"] if use_tools else [],
        # No output_type: OpenMinion 0.1.26 turns it into a submit_output
        # tool whose schema Groq's strict tool validation rejects
        # ("additionalProperties 'summary', 'confidence' not allowed",
        # 2026-12-17), and the retry loop burns the free-tier TPM budget.
        # The model returns the verdict as JSON text instead; we parse
        # and validate it locally with repair_verdict().
        session_id=session_id,
    ) as agent:
        for number in numbers:
            prompt = (
                f"Triage issue #{number}. Call get_issue first, then return the verdict."
                if use_tools else
                f"Triage this issue and return the verdict:\n"
                f"{json.dumps(issues[number], ensure_ascii=False)}"
            )
            try:
                result = agent.run(
                    prompt,
                    # Default stays 120s; the zero-key demo run sets
                    # TRIAGE_TIMEOUT_SECONDS=600 so an approval-card wait
                    # does not kill the turn (two runs died that way 16/12).
                    timeout_seconds=int(os.environ.get("TRIAGE_TIMEOUT_SECONDS", "120")),
                )
                verdict = (
                    result.output if isinstance(result.output, TriageVerdict)
                    else repair_verdict(result.text or str(result.output or ""), number)
                )
                if verdict is not None:
                    verdicts.append(verdict)
                else:
                    print(f"issue #{number}: no JSON verdict in model text:\n{result.text}", file=sys.stderr)
            except AgentOutputValidationError as exc:
                repaired = repair_verdict(exc.raw_text or "", number)
                if repaired is not None:
                    print(f"issue #{number}: verdict salvaged by local JSON repair", file=sys.stderr)
                    verdicts.append(repaired)
                else:
                    print(f"issue #{number}: model output failed validation; raw text kept:\n{exc.raw_text}", file=sys.stderr)
            except ProviderError as exc:
                print(f"issue #{number}: provider failed: {exc.code}: {exc.message}", file=sys.stderr)
            except TurnTimeoutError as exc:
                print(f"issue #{number}: turn timed out: {exc}", file=sys.stderr)
            # Free-tier TPM (Groq gpt-oss-20b: 8000/min) needs spacing
            # between issues; set TRIAGE_DELAY_SECONDS=45 for sample runs.
            delay = int(os.environ.get("TRIAGE_DELAY_SECONDS", "0"))
            if delay and number != numbers[-1]:
                time.sleep(delay)
    return verdicts


def main() -> int:
    parser = argparse.ArgumentParser(description="Triage GitHub issues with OpenMinion.")
    parser.add_argument("--issue", type=int, help="Triage one issue by number")
    parser.add_argument("--live", metavar="OWNER/REPO",
                        help="List live open issues from a repo (read-only, needs gh)")
    parser.add_argument("--session", default="issue-triage-demo",
                        help="OpenMinion session id (default: issue-triage-demo)")
    parser.add_argument("--no-tools", action="store_true",
                        help="Embed the issue in the prompt (one provider "
                             "call per issue; fits free-tier TPM limits)")
    args = parser.parse_args()

    if args.live:
        issues = load_live_issues(args.live)
        print(f"live issues in {args.live}:")
        for issue in issues:
            print(f"  #{issue['number']}: {issue['title']}")
        print("Live listing is read-only; full model triage runs on the sample set.")
        return 0

    numbers = [args.issue] if args.issue else None
    verdicts = triage(numbers, args.session, use_tools=not args.no_tools)
    for verdict in verdicts:
        print(json.dumps(verdict.model_dump(), ensure_ascii=False, indent=2))
    return 0 if verdicts else 1


if __name__ == "__main__":
    raise SystemExit(main())
