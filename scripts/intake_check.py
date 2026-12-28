"""Check that the intake prompt and worked examples follow the templates.

Standard library only. It does not call a model or Plane.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTAKE = ROOT / "agent" / "intake"
PROMPT = ROOT / "agent" / "prompts" / "intake.md"
OWNERS = {
    "missing_data": "Data Engineering",
    "no_context": "Analytics Engineering",
    "undefined_metric": "Analytics Engineering",
    "wrong_grain": "Analytics Engineering",
}


def block(text: str, name: str) -> str:
    match = re.search(rf"<!-- {name}:start -->\n(.*?)<!-- {name}:end -->", text, re.DOTALL)
    return match.group(1).strip() if match else ""


def headings(text: str) -> list[str]:
    return re.findall(r"^### (.+)$", text, re.MULTILINE)


def section(text: str, heading: str) -> str:
    match = re.search(rf"^### {re.escape(heading)}\n(.*?)(?=^### |\Z)", text, re.DOTALL | re.MULTILINE)
    return match.group(1).strip() if match else ""


def check_example(text: str, templates: dict[str, str]) -> list[str]:
    problems = []
    ticket, prd = block(text, "ticket"), block(text, "prd")
    for name, body in (("ticket", ticket), ("prd", prd)):
        if headings(body) != headings(templates[name]):
            problems.append(f"{name} headings differ from the template")
        if any(not section(body, heading) for heading in headings(body)):
            problems.append(f"{name} has an empty section")
        if re.search(r"<[a-z]", body):
            problems.append(f"{name} has an unfilled slot")
    if "**Invented.**" not in text:
        problems.append("not labelled as invented")

    json_blocks = re.findall(r"```json\n(.*?)```", text, re.DOTALL)
    if len(json_blocks) != 2:
        return problems + ["expected a handoff and a work item fields JSON block"]
    handoff, fields = (json.loads(item) for item in json_blocks)
    code = handoff["reason_code"]
    if code not in OWNERS:
        return problems + [f"unknown reason_code {code}"]
    if handoff["question"] not in section(ticket, "Question asked"):
        problems.append("ticket does not quote the original question")
    expected = [
        "analytics-intake",
        "reason-" + code.replace("_", "-"),
        "owner-" + OWNERS[code].lower().replace(" ", "-"),
    ]
    if fields["labels"] != expected:
        problems.append("labels do not match the reason code")
    if fields["priority"] not in {"high", "medium", "low"}:
        problems.append("priority is not high, medium or low")
    if f"Suggested owner: {OWNERS[code]}." not in prd:
        problems.append("PRD owner does not match the reason code")
    title = fields["name"]
    if len(title) > 100 or not ticket.startswith(f"Title: {title}\n") or not prd.startswith(f"PRD: {title}\n"):
        problems.append("titles differ or are too long")
    needed_by = fields.get("target_date", "No date given")
    if any(f"Needed by: {needed_by}" not in body for body in (ticket, prd)):
        problems.append("needed-by date differs between fields, ticket and PRD")
    if ("target_date" not in fields) != (fields["priority"] == "low"):
        problems.append("priority does not match the needed-by date")
    for heading in ("Acceptance checks", "Open questions"):
        if section(ticket, heading) != section(prd, heading):
            problems.append(f"{heading} differ between ticket and PRD")

    # The stakeholder's "create" has to answer the latest draft, and come before the ticket.
    turns = re.findall(r"^\*\*([^*:]+):\*\* (.*?)(?=^\*\*[^*:]+:\*\* |^## |\Z)", text, re.DOTALL | re.MULTILINE)
    created = [i for i, (who, said) in enumerate(turns) if who == "Agent" and said.startswith("Created ")]
    if len(created) != 1 or created[0] < 2:
        problems.append("expected exactly one creation, after a confirmation")
    else:
        i = created[0]
        if turns[i - 1][0] == "Agent" or turns[i - 1][1].strip() != "create":
            problems.append("ticket created without the stakeholder's yes")
        if "Reply **create**" not in turns[i - 2][1]:
            problems.append("the yes does not follow a draft")
    asking = [said for who, said in turns if who == "Agent" and re.search(r"^1\. ", said, re.MULTILINE)]
    if len(asking) > 2 or any(len(re.findall(r"^\d\. ", said, re.MULTILINE)) > 3 for said in asking):
        problems.append("too many follow-up questions")
    return problems


def main() -> None:
    templates = {
        "ticket": block((INTAKE / "plane_work_item.md").read_text(), "ticket"),
        "prd": block((INTAKE / "prd.md").read_text(), "prd"),
    }
    prompt = PROMPT.read_text()
    problems = []
    for name, body in templates.items():
        if not body or block(prompt, name) != body:
            problems.append(f"prompt: {name} template differs from agent/intake")
    examples = sorted((INTAKE / "examples").glob("*.md"))
    if not examples:
        problems.append("no examples found")
    for path in examples:
        problems += [f"{path.name}: {item}" for item in check_example(path.read_text(), templates)]
    if problems:
        sys.exit("\n".join(problems))
    print(f"intake ok, prompt and {len(examples)} examples follow the templates")


if __name__ == "__main__":
    main()
