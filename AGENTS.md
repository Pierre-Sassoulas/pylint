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
