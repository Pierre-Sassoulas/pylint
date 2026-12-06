# Agent guidelines

This file only holds what is specific to agents. Everything else is in the contributor
guide, in `doc/development_guide/`: it applies to you too. Read these sections before
you start:

- Check that nobody is working on the issue: see "Checking that nobody is working on it
  yet" in `doc/development_guide/contributor_guide/contribute.rst`.
- Creating a pull request: same file, "Creating a pull request".
- Cover every new line and branch: "Covering every new line and branch" in
  `doc/development_guide/contributor_guide/tests/writing_test.rst`.
- Writing checker code: "Checking node types" in
  `doc/development_guide/how_tos/custom_checkers.rst`.
- Examples in the documentation: "Writing documentation examples" in
  `doc/development_guide/contributor_guide/documentation.rst`.
- Generated documentation files: "Regenerating generated files" in the same file.
- Defining a message, reproducing a crash, and `safe_infer`: "Defining a Message",
  "Reproducing a crash" and "Checking node types" in
  `doc/development_guide/how_tos/custom_checkers.rst`.
- Naming in tests, files with Windows line endings, and Codecov errors on unchanged
  lines: `doc/development_guide/contributor_guide/tests/writing_test.rst`.
- Checks that only run in CI (spelling) and comments that look like pragmas: "Tips for
  Getting Started with Pylint Development" in
  `doc/development_guide/contributor_guide/contribute.rst`.

## Rules only for agents

### Check for existing work twice, with the API

Check that nobody is working on the issue twice: before you start, and again right
before you open your pull request. Someone may have opened one in between. What each
result means, and when a claim has expired, is in "Checking that nobody is working on it
yet" in `doc/development_guide/contributor_guide/contribute.rst`. Get the data with
these commands.

#### Step 1: list the pull requests linked to the issue

On GitHub, the pull requests that will close an issue appear in the "Development" box of
the issue's sidebar. Get that list with this command. Only change `11459` to your issue
number:

```shell
gh api graphql -F number=11459 -f query='
query($number: Int!) {
  repository(owner: "pylint-dev", name: "pylint") {
    issue(number: $number) {
      closedByPullRequestsReferences(first: 50, includeClosedPrs: true) {
        nodes { number state url author { login } }
      }
    }
  }
}' --jq '.data.repository.issue.closedByPullRequestsReferences.nodes[] | "\(.state) \(.url) by \(.author.login)"'
```

Each output line is one pull request, with its state. Example output:

```text
OPEN https://github.com/pylint-dev/pylint/pull/11460 by agustin18
CLOSED https://github.com/pylint-dev/pylint/pull/11542 by aipd506
```

If `gh` is not installed or not logged in, read the same data from the issue's web page.
It works without a GitHub account. Only change `11459` to your issue number:

```shell
curl -sL https://github.com/pylint-dev/pylint/issues/11459 | python3 -c '
import json, sys
page = sys.stdin.read()
key = "\"closedByPullRequestsReferences\":"
start = page.find(key)
if start == -1:
    sys.exit("Development data not found: is this an issue URL, not a pull request URL?")
data, _ = json.JSONDecoder().raw_decode(page, start + len(key))
for pr in data["nodes"]:
    print(pr["state"], pr["url"])
'
```

The output is the same as above, without the author.

#### Step 2: search for pull requests that are not linked

Step 1 only finds pull requests that say `Closes #<number>` (or `Fixes`, `Resolves`), or
that a maintainer linked by hand. A pull request that only mentions the issue, or forgot
to mention it, is not in that list. Search for those too:

```shell
gh pr list --repo pylint-dev/pylint --state open --search "11459"
gh pr list --repo pylint-dev/pylint --state open --search "<key words from the issue title>"
```

#### Step 3: check if someone said they are working on it

List the issue's comments with their dates. Only change `11459` to your issue number:

```shell
gh issue view 11459 --repo pylint-dev/pylint --json comments --jq '.comments[] | "\(.createdAt[:10]) \(.author.login): \(.body | gsub("\n"; " ") | .[:100])"'
```

Without `gh`, read the comments on the issue's web page.

### Test the code you changed, not another copy

If you work in a git worktree, or if pylint is installed in editable mode from another
checkout, Python may import that other copy. Your tests then pass or fail for code you
did not write. Before you trust a result, check where pylint comes from:

```shell
python -c "import pylint; print(pylint.__file__)"
```

It must point into the checkout you are editing. The safest setup is one virtual
environment per worktree, with an editable install of that worktree
(`pip install -e .`). `python tests/test_functional.py --update-functional-output` is
the easiest command to get wrong: it starts from `tests/`, so it can rewrite the `.txt`
files of the other checkout and leave yours unchanged.

### Do not use `git stash`

The stash is shared by every worktree of a repository. If other sessions work in the
same repository, your `git stash pop` can apply their changes, and theirs can apply
yours. To set a change aside, save it with `git diff > change.patch`, then restore it
with `git apply change.patch`. To compare two versions of one file, use
`git checkout HEAD~1 -- <file>` and `git checkout HEAD -- <file>`.

### Keep the line endings of the files you rewrite

Some test files use Windows line endings on purpose, and git does not normalize them
(see `.gitattributes`). Python's `open(path).read()` followed by
`open(path, "w").write(...)` silently converts them, and the diff then shows every line
as changed. When a script rewrites a file, open it with `newline=""`. After any scripted
edit or conflict resolution, check `git diff --stat`: a large count for a small change
means the line endings changed.

### Prove that a new test fails without the fix

Undoing the fix, running the test and putting the fix back is a fast cycle with two
traps:

- Tests that compare with an expected file through `pytest-remaster` rewrite that file
  when they fail. Run them with `--no-remaster` to see the failure without changing the
  file, and check `git diff` on the expected files before you commit.
- Python reuses a cached `.pyc` when the source file has the same size and the same
  modification time, to the second. An edit that keeps the same length, undone and
  redone within one second, runs the old code. Delete the module's `__pycache__` or wait
  one second before you run the tests again.

### Find the commit that changed a behavior

A `git bisect` that installs pylint at every step can give a confident wrong answer:

- setuptools keeps a `build/lib` directory between checkouts, so files deleted in later
  commits stay in every wheel. Delete `build/`, `*.egg-info` and the installed package
  before each install.
- In shell, `rc=$?` after a pipeline holds the exit code of the last command, not of
  pylint. Capture the exit code before you filter the output.
- The astroid requirement is a range. Install the astroid version that commit pinned for
  its own tests (`requirements_test_min.txt`), or each step depends on the one before.

Check the result by hand: run the commit and its parent, and print the pylint and
astroid versions on both sides.

### Lint large projects for one message

When you check a new or changed message against the primer projects, memory grows with
`--jobs` but speed does not: every process builds its own astroid cache, and `-j 8` was
slower than `-j 4` on pandas. Run one pylint process per project, with
`--jobs 2 --persistent=no --disable=all --enable=<message>`. Lint a clone of CPython's
`Lib` with `--jobs 1`: in parallel mode it shadows the standard library, and a fast
result is a crash, not a clean run.

### Put follow-up work in the pull request it belongs to

If a change answers a review comment, or completes an open pull request, add it as a
commit to that pull request. Do not open a new pull request that depends on an open one.

### Choosing release highlights

When you write the summary of a minor release, read every entry of the changelog section
first and rank them by impact on users: performance, Python version support, new checks,
breaking changes for plugin authors. Do not pick from the work you remember doing. Give
each performance change its own figure, taken from its changelog entry.
