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
import subprocess
import sys
from pathlib import Path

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
    "If the issue text is unclear, say so in next_action."
)


def triage(issue_numbers: list[int] | None, session_id: str) -> list[TriageVerdict]:
    """Run one OpenMinion session and return a verdict per issue."""
    numbers = issue_numbers or [i["number"] for i in load_sample_issues()]
    verdicts: list[TriageVerdict] = []
    with Agent(
        instructions=INSTRUCTIONS,
        tools=[list_issues, get_issue],
        forced_tools=["list_issues"],
        output_type=TriageVerdict,
        session_id=session_id,
    ) as agent:
        for number in numbers:
            try:
                result = agent.run(
                    f"Triage issue #{number}. Call get_issue first, then return the verdict.",
                    timeout_seconds=120,
                )
                verdicts.append(result.output)
            except AgentOutputValidationError as exc:
                print(f"issue #{number}: model output failed validation; raw text kept:\n{exc.raw_text}", file=sys.stderr)
            except ProviderError as exc:
                print(f"issue #{number}: provider failed: {exc.code}: {exc.message}", file=sys.stderr)
            except TurnTimeoutError as exc:
                print(f"issue #{number}: turn timed out: {exc}", file=sys.stderr)
    return verdicts


def main() -> int:
    parser = argparse.ArgumentParser(description="Triage GitHub issues with OpenMinion.")
    parser.add_argument("--issue", type=int, help="Triage one issue by number")
    parser.add_argument("--live", metavar="OWNER/REPO",
                        help="List live open issues from a repo (read-only, needs gh)")
    parser.add_argument("--session", default="issue-triage-demo",
                        help="OpenMinion session id (default: issue-triage-demo)")
    args = parser.parse_args()

    if args.live:
        issues = load_live_issues(args.live)
        print(f"live issues in {args.live}:")
        for issue in issues:
            print(f"  #{issue['number']}: {issue['title']}")
        print("Live listing is read-only; full model triage runs on the sample set.")
        return 0

    numbers = [args.issue] if args.issue else None
    verdicts = triage(numbers, args.session)
    for verdict in verdicts:
        print(json.dumps(verdict.model_dump(), ensure_ascii=False, indent=2))
    return 0 if verdicts else 1


if __name__ == "__main__":
    raise SystemExit(main())
