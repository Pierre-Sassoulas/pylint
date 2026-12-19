"""Record which open PRs have an offline AI review draft and whether it is current.

A draft is a ``review-<number>.md`` file in the main pylint checkout. For each
open PR that has a draft or a review by the owner, this compares the draft's
modification time, the owner's last review and the head commit date:

- ``ready``: draft newer than the head commit, not posted yet.
- ``stale``: the author pushed after the draft was written.
- ``posted``: the owner reviewed after the draft (or without one), no push since.
- ``rereview``: the author pushed after the owner's last review.

Open PRs absent from the output have no AI review yet.
"""

from __future__ import annotations

import datetime
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).parent
DRAFTS = Path.home() / "git" / "pylint"
OWNER = "Pierre-Sassoulas"


def iso_mtime(path: Path) -> str:
    stamp = datetime.datetime.fromtimestamp(path.stat().st_mtime, datetime.UTC)
    return stamp.strftime("%Y-%m-%dT%H:%M:%SZ")


def pr_dates(number: int) -> tuple[str, str]:
    out = subprocess.run(
        ["gh", "pr", "view", str(number), "-R", "pylint-dev/pylint", "--json", "commits,reviews"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    data = json.loads(out)
    commit = data["commits"][-1]["committedDate"] if data["commits"] else ""
    mine = [r["submittedAt"] for r in data["reviews"] if r["author"]["login"] == OWNER]
    return commit, max(mine, default="")


def status(draft: str, commit: str, mine: str) -> str:
    if mine and mine >= draft:
        return "rereview" if commit > mine else "posted"
    return "ready" if draft >= commit else "stale"


def main() -> None:
    prs = json.loads((HERE / "pr_queue_data.json").read_text(encoding="utf-8"))["prs"]
    result: dict[str, dict[str, str]] = {}
    for pr in prs:
        number = pr["n"]
        if pr["a"] == OWNER:
            continue
        path = DRAFTS / f"review-{number}.md"
        if not path.exists() and OWNER not in pr["mrev"]:
            continue
        draft = iso_mtime(path) if path.exists() else ""
        commit, mine = pr_dates(number)
        result[str(number)] = {
            "status": status(draft, commit, mine),
            "draft": draft,
            "commit": commit,
            "mine": mine,
        }
    out = HERE / "ai_reviews.json"
    out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    counts: dict[str, int] = {}
    for entry in result.values():
        counts[entry["status"]] = counts.get(entry["status"], 0) + 1
    print(f"wrote {out}: {counts}")


if __name__ == "__main__":
    main()
