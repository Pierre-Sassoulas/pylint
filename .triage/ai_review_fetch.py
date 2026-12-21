"""Record which open PRs have an offline AI review draft and whether it is current.

A draft is a ``review-<number>.md`` file in the repository's main checkout
(``~/git/pylint`` or ``~/git/astroid``). For each
open PR that has a draft or a review by the owner, this compares the draft's
modification time, the owner's last review and the head commit date:

- ``ready``: draft newer than the head commit, not posted yet.
- ``stale``: the author pushed after the draft was written.
- ``posted``: the owner reviewed after the draft (or without one), no push since.
- ``rereview``: the author pushed after the owner's last review.

Open PRs absent from the output have no AI review yet. Writes ``ai_reviews.json``
(pylint) and ``ai_reviews_astroid.json`` (astroid; its data has no reviewer
list, so the owner's reviews come from one ``gh pr list`` call).
"""

from __future__ import annotations

import datetime
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).parent
REPOS = {
    "pylint": ("pr_queue_data.json", "ai_reviews.json"),
    "astroid": ("astroid_queue_data.json", "ai_reviews_astroid.json"),
}
OWNER = "Pierre-Sassoulas"


def iso_mtime(path: Path) -> str:
    stamp = datetime.datetime.fromtimestamp(path.stat().st_mtime, datetime.UTC)
    return stamp.strftime("%Y-%m-%dT%H:%M:%SZ")


def pr_dates(repo: str, number: int) -> tuple[str, str]:
    out = subprocess.run(
        ["gh", "pr", "view", str(number), "-R", f"pylint-dev/{repo}", "--json", "commits,reviews"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    data = json.loads(out)
    commit = data["commits"][-1]["committedDate"] if data["commits"] else ""
    mine = [
        r["submittedAt"]
        for r in data["reviews"]
        if r["author"]["login"] == OWNER and r["submittedAt"]
    ]
    return commit, max(mine, default="")


def status(draft: str, commit: str, mine: str) -> str:
    if mine and mine >= draft:
        return "rereview" if commit > mine else "posted"
    return "ready" if draft >= commit else "stale"


def reviewed_by_owner(repo: str) -> set[int]:
    out = subprocess.run(
        ["gh", "pr", "list", "-R", f"pylint-dev/{repo}", "--state", "open", "--limit", "500",
         "--json", "number,reviews"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return {
        pr["number"] for pr in json.loads(out)
        if any(r["author"]["login"] == OWNER for r in pr["reviews"])
    }


def fetch(repo: str) -> None:
    data_file, out_file = REPOS[repo]
    drafts = Path.home() / "git" / repo
    prs = json.loads((HERE / data_file).read_text(encoding="utf-8"))["prs"]
    reviewed = reviewed_by_owner(repo) if repo == "astroid" else set()
    result: dict[str, dict[str, str]] = {}
    for pr in prs:
        number = pr["n"]
        if pr["a"] == OWNER:
            continue
        path = drafts / f"review-{number}.md"
        if not path.exists() and OWNER not in pr.get("mrev", ()) and number not in reviewed:
            continue
        draft = iso_mtime(path) if path.exists() else ""
        commit, mine = pr_dates(repo, number)
        result[str(number)] = {
            "status": status(draft, commit, mine),
            "draft": draft,
            "commit": commit,
            "mine": mine,
        }
    out = HERE / out_file
    out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    counts: dict[str, int] = {}
    for entry in result.values():
        counts[entry["status"]] = counts.get(entry["status"], 0) + 1
    print(f"wrote {out}: {counts}")


def main() -> None:
    for repo in REPOS:
        fetch(repo)


if __name__ == "__main__":
    main()
