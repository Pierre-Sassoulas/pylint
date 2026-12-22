"""Render `pr-queue.html` from `pr_queue_data.json`.

The JSON holds only what the GitHub API said on the snapshot date: pull request
metadata, check-run outcomes, reviews, and the linked issues with their labels.
The lane each pull request sits in, and the two sentences next to it, are the
triage judgement and live in `V` below.

Refresh the JSON with `pr_queue_fetch.sh`, then re-run this file.
"""

from __future__ import annotations

import html
import json
import pathlib
import re

import proposed_labels
import takeover

HERE = pathlib.Path(__file__).resolve().parent
DATA = json.loads((HERE / "pr_queue_data.json").read_text())
OUT = HERE / "pr-queue.html"

rows = {r["n"]: r for r in DATA["prs"]}
issues = {i["number"]: i for i in DATA["issues"]}
# Categorize first, prioritize second: labels proposed in this pass but not yet
# applied on GitHub count in the ranking, and the page lists the commands.
ON_GITHUB = {n: list(r["labels"]) for n, r in rows.items()} | {
    n: list(i["labels"]) for n, i in issues.items()
}
for _n, _r in rows.items():
    _r["labels"] = proposed_labels.merge("pylint", _n, _r["labels"])
for _n, _i in issues.items():
    _i["labels"] = proposed_labels.merge("pylint", _n, _i["labels"])

# lane key -> (label, stripe var, one-line rubric)
LANES = {
    "merge": (
        "Merge lane",
        "var(--good)",
        "Reviewed and green, or one green run away. Nothing left to decide.",
    ),
    "review": (
        "Review now",
        "var(--accent)",
        "Full CI green, no maintainer has looked, and the issue behind it is still open.",
    ),
    "approve": (
        "Approve the run",
        "var(--warn)",
        "Held in <code>action_required</code>: the test matrix has never run, so there is nothing to review yet. "
        "One click each.",
    ),
    "retrigger": (
        "Retrigger CI",
        "var(--warn)",
        "No test workflow at all — the queued run expired before anyone approved it. Needs a push or a "
        "close/reopen, not a click.",
    ),
    "author": (
        "Author's move",
        "var(--ink-faint)",
        "Red CI or requested changes. Waiting on the contributor, not on you.",
    ),
    "decide": (
        "Decide first",
        "var(--dup)",
        "The code is not the blocker — the behaviour it introduces has never been agreed.",
    ),
    "stale": (
        "Stale / take over",
        "var(--ink-faint)",
        "Author gone for a year or more. Take the branch over or close it.",
    ),
}

# n: (lane, verdict-chip-text, chip-class, finding, action)
V = {
    # ---- merge lane -------------------------------------------------------
    11640: (
        "author",
        "changes",
        "confirmed",
        "Issue 9237 (pyreverse bug): an empty module still wrote a <code>classes</code> diagram holding only the header. You approved on 11 October and asked DudeNr33 to confirm. 53 green, one cancelled job. Waiting on DudeNr33, not on you. 8 November: DudeNr33 requested changes: test <code>diagram.objects</code> instead, since <code>pyreverse --max-depth 0 a.py b.py</code> on two empty files writes an empty <code>packages.mmd</code> too.",
        "Wait for the author to apply DudeNr33's suggestion.",
    ),
    # ---- review now -------------------------------------------------------
    12137: (
        "review",
        "FP",
        "fp",
        "consider-swap-variables no longer fires when the temporary is read after the swap",
        "AI review",
    ),
    12136: (
        "review",
        "suggestion text",
        "bug",
        "Keeps parentheses around lower-precedence operands in singleton-comparison and implicit-booleaness suggestions (#12074)",
        "AI review",
    ),
    12130: (
        "review",
        "new",
        "fp",
        "consider-using-namedtuple-or-dataclass on dict entries unpacked as **kwargs. code_style +19-1. Closes #10478, only PR.",
        "Review.",
    ),
    12129: (
        "review",
        "new",
        "fp",
        "consider-using-any-or-all suggested nested any()/all() when the loop condition already calls them. Refs #10052, only PR.",
        "Review; sibling of 12013/12048 any-or-all FPs.",
    ),
    12126: (
        "review",
        "new",
        "fn",
        "line-too-long disable at end of a comment line silenced the rest of the block; message_state_handler +22-1, functional test. Closes #3367, only PR.",
        "Review: pragma scope change, check other messages and block pragmas unaffected.",
    ),
    12044: (
        "review",
        "running",
        "bug",
        "New by aksbhaskar: regression in 4.2.0, a pragma in an indented comment-only line no longer counts the text before it for line-too-long. format.py +44/-1, fragment, functional test. Diff read 15 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 15 December evening. Author asks 20 December for a rerun of the cancelled macOS 3.11 job. macOS job rerun 21 December.",
        "Review once green (regression, backport 4.2.x).",
    ),
    12043: (
        "review",
        "running",
        "fp",
        "New by aksbhaskar for issue 8486: used-before-assignment ignores that the value of an assignment is evaluated before its targets. variables.py +78/-1. Diff read 15 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 15 December evening. Author pushed bdd4caa14 16 December: docstring quoting only, interdiff read clean. Runs held again. Runs approved 18 December. 18 December failures are git checkout exit 128 (runner), not the change. Failed jobs rerun 21 December.",
        "Review once green.",
    ),
    11664: (
        "review",
        "green",
        "feature",
        "New, 426 lines by Julfried: directory-based pyreverse functional tests (regular and namespace packages), sharing the config parsing with the single-file tests. Only the changelog check is red. 8 November: DudeNr33 requested changes (split a test with/without config, reword the <code>.rc</code> paragraph, explain <code>packages</code> vs <code>package_diagrams</code> dirs). Pyreverse primer no effect. DudeNr33 19 December: looks really clean, does not mind the size; only 11881, 11205, 11789 touch pyreverse functional tests.",
        "Post your approval (draft ready), then rebase 11789.",
    ),
    12080: (
        "review",
        "green",
        "fp",
        "New by parabol123654 (2 merged PRs): unnecessary-list/dict-index-lookup when the iterated name is rebound inside the loop. refactoring_checker.py +24/-3, tests. No linked issue. Author 19 December: only regressed benchmark is ModifiedIterationChecker -2.1%, not touched by the PR (CodSpeed noise).",
        "Review.",
    ),
    12051: (
        "review",
        "green",
        "bug",
        "New by vinod-codes, companion to astroid 3554 (qname of collections.abc classes): four checks hardcode _collections_abc.* names; accept both spellings. +63/-2, no test of its own. Diff read 16 December: clean, ASCII only, no CI or config files. Runs approved, green.",
        "Review with astroid 3554.",
    ),
    12081: (
        "review",
        "running",
        "fp",
        "New by sohan-bhat for issue 10348 (2 earlier attempts closed: 11326, 11401): too-few-public-methods counts names bound to property(...), a property factory, or a descriptor. design_analysis.py +39/-1, tests +85.",
        "Review when green (check primer, earlier attempts' astropy changes).",
    ),
    12056: (
        "review",
        "running",
        "fp",
        "New by SomSamantray for issue 8327: isinstance-second-argument-not-valid-type on a functional Enum (astroid models it as an instance). typecheck.py +43/-6. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 18 December.",
        "Review.",
    ),
    12064: (
        "review",
        "running",
        "fp",
        "New by AryanGurav106 for issue 6748: used-before-assignment after a bare annotation in a class body. variables.py +68/-0. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 18 December.",
        "Review.",
    ),
    12057: (
        "review",
        "running",
        "fp",
        "New by AnshulDesai for issue 8394: undefined-loop-variable after an emptiness check on an uninferable iterable. variables.py +82/-0 (mostly tests). Diff read 18 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 18 December.",
        "Review.",
    ),
    12067: (
        "review",
        "running",
        "fp",
        "New by barust-a for issue 5784: unexpected-keyword-arg for decorators usable bare or with arguments. typecheck.py +146/-0. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 18 December.",
        "Review.",
    ),
    12053: (
        "review",
        "running",
        "bug",
        "New by stordkled for issue 12052: unnecessary-negation suggestion drops operand parentheses and changes meaning (not (a or b) == 1 -> a or b != 1). not_checker.py +32/-4. Diff read 16 December: clean, ASCII only, no CI or config files. Runs approved 18 December.",
        "Review.",
    ),
    12063: (
        "review",
        "running",
        "bug",
        "New by Tips4tripsapp for issue 9559: pyreverse package diagrams miss relative sibling imports. diadefslib.py +58/-1. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 18 December.",
        "Review.",
    ),
    12062: (
        "review",
        "running",
        "bug",
        "New by mayoka0 for issue 6683: pyreverse PlantUML aliases with non-identifier characters give invalid output; sanitize them. plantuml_printer.py +94/-3. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 18 December.",
        "Review.",
    ),
    12059: (
        "review",
        "running",
        "bug",
        "New by ano543: consider-using-any-or-all suggestion drops parentheses around a conditional iterable (for_any_all). +15/-0. Same extension as 12013 and 12048. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 18 December.",
        "Review.",
    ),
    12020: (
        "review",
        "running",
        "confirmed",
        "Block pragma on a backslash continuation line only covered the first physical line. Closes 9834. Touches file_state.py and message_state_handler.py like 11996 (Needs decision): overlap. +106/-31, diff read clean (BOM in the test file). Runs approved 14 December. Changelog Entry Check red: no fragment. Author added fragment 9834.bugfix 15 December; interdiff read, fragment only. Runs held again. Runs approved 15 December evening. Author force-pushed 17 December (rebase + fragment trailing newline, 9b4a523ae); interdiff read, fragment only. Runs held again. Runs approved 18 December.",
        "Review with 11996.",
    ),
    12055: (
        "review",
        "running",
        "crash",
        "New by mayoka0 for issue 7389: pyreverse extract_classes RecursionError on deep class graphs (-c); made iterative. diadefslib.py +45/-10, unit test. Diff read 16 December: clean, ASCII only, no CI or config files. Runs approved 18 December.",
        "Review (crash).",
    ),
    12068: (
        "review",
        "running",
        "crash",
        "New by chrikrah: regression in 4.2.0 (since 11744, Run splits at the first --): pyreverse crashes when -- separates its options from the modules. pyreverse/main.py +26/-1, test, fragment 7003.bugfix. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 18 December.",
        "Review (crash regression, backport 4.2.x).",
    ),
    11735: (
        "review",
        "green",
        "confirmed",
        "51 lines by summeriver13 for issue 8880 (FP, 0 reactions): <code>redefined-outer-name</code> in <code>demo.py</code> pointing at <code>demo.x = ...</code> in another linted file, only with <code>-j 1</code>. astroid puts that <code>AssignAttr</code> in <code>demo</code>'s locals; the fix keeps only definitions whose root is the module itself. Test fails on main, passes with the PR. Force-pushed 25 October: full CI and codecov green, primer no effect. summeriver13 asks for review 18 December: serial and parallel runs now agree.",
        "Review.",
    ),
    11654: (
        "review",
        "green",
        "confirmed",
        "New, 18 lines by agustin18 for issue 5270 (FN): <code>signature-differs</code> missed keyword-only argument changes. 43/43 green. agustin18 pushed 21cd9ba 15 December after sohan-bhat's review; green; primer adds one home-assistant signature-differs, a true positive per sohan-bhat. sohan-bhat: one case left (keyword-only with **kwargs), pinned quiet by a test. sohan-bhat 16 December: retracts the **kwargs advice (62 new primer messages, 60 with **kwargs); agustin18 pushed 'Preserve compatible overrides of optional keyword-only parameters'. Green.",
        "Review (check primer is back to ~2).",
    ),
    11963: (
        "review",
        "green",
        "maintenance",
        "New (10 December), +10/-22 by pylaterreur, closes 11092: astroid &gt;= 4.4.1 is now the minimum, so removes the namespace-package retry in <code>_modpath_from_file</code> (its TODO waited for astroid 3445) and unpins the PyPy job from 7.3.20 (astroid 3083 fixed the 7.3.22 crash). Touches <code>.github/workflows/tests.yaml</code> (one line, python-version only). CI green incl. PyPy latest (CodSpeed noise), primer no effect. Author explains CodSpeed cold-start delta as runner variance (different runner image). Pierre requested changes 18:30; tests red on 3.11-3.13 after new push. Author pushed 16 December: keeps the namespace package retry in module discovery (your request-changes point). Green.",
        "Re-review (your change request).",
    ),
    11891: (
        "review",
        "green",
        "fn",
        "Trusted (kasium). Pierre's review 15 December asked for the old check OR a namespace/option match; kasium proposed it, Pierre: 'Sounds good'. kasium merged main and pushed 4a7d2b43f 16 December; fragment now 10739.false_positive. Primer: no effect. CI on 4a7d2b43f: documentation job and codecov/patch red (new option: regenerate docs, cover the new branch). Needs specification label still on, though the approach is agreed. kasium pushed fb637a237 16 December: documentation and coverage fixed; all green except macOS 3.11 cancelled (known flake), so coverage combine skipped. Primer: no effect. macOS rerun green 17 December.",
        "Review (trusted); remove Needs specification.",
    ),
    11995: (
        "review",
        "running",
        "maintenance",
        "Doc only: simplifiable-if-statement bad/good examples made equivalent. +13/-1, diff read clean. Runs approved 13 December evening. Only Changelog Entry Check red, ran before Skip news label. Author added a fragment 15 December (11995.other); interdiff read, fragment only. Runs held again. Runs approved 15 December evening.",
        "Wait for CI, then quick review.",
    ),
    12034: (
        "review",
        "running",
        "fp",
        "New by Yahiro025 for issue 8301 (useless-suppression on a disable at the closing quotes of a multiline docstring, only open PR): use the previous token's start line in message_state_handler. +14/-8, fragment, functional test. Diff read clean, ASCII only. Runs held. Runs approved 15 December evening.",
        "Wait for CI, then review.",
    ),
    11747: (
        "review",
        "green",
        "confirmed",
        "New, 59 lines by InnoxCodes for issue 7720 (FP, regression since 2.6): <code>undefined-variable</code> on a class decorator whose name the class body also defines. Class decorators are evaluated in the enclosing scope; new <code>utils.is_class_decorator_name</code> makes the class consumer skip them. Not run locally. Runs never approved: expired 27 November with 0 jobs (all red). Diff read 15 December: clean, ASCII only, no CI or config files. Regression since 2.6. Pierre rebased 15 December; runs reran: green, codecov full.",
        "Review (regression since 2.6).",
    ),
    12039: (
        "review",
        "green",
        "fn",
        "New by vinod-codes for issue 10364: comparison-with-callable also counts a class written as a name or attribute (MyClass == 786, type(x) == list). +117/-22, touches 5 other functional outputs (new messages). Diff read 15 December: clean, ASCII only, no CI or config files. Green; check the primer.",
        "Review (new messages: check primer noise).",
    ),
    12038: (
        "review",
        "green",
        "fn",
        "New by vinod-codes, refs 10679: disallowed-name skipped on every NameChecker path that skips invalid-name; complementary to 11241. name_checker +151/-23. Diff read 15 December: clean, ASCII only, no CI or config files. Green.",
        "Review (check overlap with 11241).",
    ),
    12036: (
        "review",
        "green",
        "fp",
        "New by parabol123654 (12001, 12002 merged) : use-maxsplit-arg FP when the index can hold several values. recommendation_checker.py +20/-3. Diff read 15 December: clean, ASCII only, no CI or config files. Green.",
        "Review.",
    ),
    12042: (
        "review",
        "green",
        "fp",
        "New by shashank11yadav for issue 12041: unreachable after a match whose case guard calls a terminating function; follow-up of merged 11982. checkers/utils.py +42/-4, unit and functional tests. Diff read 15 December: clean, ASCII only, no CI or config files. Green.",
        "Review.",
    ),
    12046: (
        "review",
        "running",
        "crash",
        "New by shashank11yadav (author of merged crash fixes 12023, 12025) for issue 12045: astroid-error on a method decorated with a class whose metaclass sets __get__ to an uninferable value. class_checker.py +43/-1, regression test. Diff read 15 December: clean, ASCII only, no CI or config files. CI running.",
        "Review when green (crash, backport 4.2.x).",
    ),
    11790: (
        "review",
        "green",
        "confirmed",
        "New, 42 lines by vidigoat for issue 8129 (FP, <em>Needs PR</em>): <code>expression-not-assigned</code> on <code>f1() if test else f2()</code> as a statement. New <code>_is_call_await_or_yield()</code> accepts an <code>IfExp</code> whose every branch is a call, an <code>await</code> or a <code>yield</code>. Small, matches the issue discussion. Only PR. Not run locally. 8 November: 46 green; primer removes the one sentry <code>expression-not-assigned</code> on <code>a.append(x) if c else a.append(y)</code>, the issue's exact case. sohan-bhat review 15 December: 17 variants tested, one case loses a warning that looks real.",
        "Review (read sohan-bhat's lost-warning case).",
    ),
    12028: (
        "review",
        "green",
        "fp",
        "New by sohan-bhat for issue 5263 (cell-var-from-loop FP, Needs PR, only open PR): skip the message for a nested def only called in the same loop iteration. +283/-3; adds cached helper <code>name_reads_and_globals</code> in checkers/utils.py (registered in clear_lru_cache). Diff read clean, ASCII only. Runs already ran (not first-time): all green, primer green.",
        "Review (FP; check the four conditions and the cache size).",
    ),
    11991: (
        "review",
        "green",
        "confirmed",
        "New (13 December), +82/-12 by phatstraws, no issue: pyreverse dropped positional-only and keyword-only parameters in printed method signatures (<code>printer.py</code>, <code>utils.py</code>). Diff read 13 December: no CI or config files, no risky calls, ASCII only. Runs held.  Runs approved 13 December. Same head, runs held again after approval. Runs approved 13 December evening. Red 13 December: no changelog fragment, and pylint self-lint flags `parsed_args == []` in tests/pyreverse/test_printer.py. New push f29c9a557: fragment + `not parsed_args`, read clean. Runs held again. Runs approved 13 December night. CI green after approved runs.",
        "Review.",
    ),
    11961: (
        'review',
        'green',
        'fp',
        'New (10 December), +119 by driftwright, closes 10144 (pydantic <code>model_fields</code>): a method wrapped by a decorator returning a descriptor (class with <code>__get__</code>) is no longer inferred as the function, so <code>not-an-iterable</code>/<code>unsupported-membership-test</code> stop. CI green (macOS cancelled, so coverage skipped). Primer: removes <code>unsupported-membership-test</code> FPs in astropy and home-assistant, adds none.',
        'Review (FP, 4.3.0; rerun macOS for coverage).',
    ),
    11907: (
        "decide",
        "design",
        "confirmed",
        "New (2 December), docs only by yushao2 for issue 10262 (Question, Needs decision): <code>too-many-statements</code> details now say nested function statements count in the enclosing function, with a bad/good example pair (inner function vs module-level helper). Documents the current behaviour, so it answers the question without deciding to change it. Green.",
        "Decide issue 10262 (keep counting nested statements?) first; if yes, merge it and close 10262.",
    ),
    11894: (
        "review",
        "green",
        "confirmed",
        "New, docs only by aryankinha (part of issue 9052): the Pyreverse <code>ClassChecker</code> example used a re-exported path and produced an empty diagram; now uses the defining module and shows how to keep two generations of ancestors. Green, <code>other</code> fragment.",
        "Merge: docs.",
    ),
    11871: (
        "decide",
        "design",
        "confirmed",
        "New, 97 lines by abhinavrastogi2627 for issue 9053 (Needs decision): docstyle quote checks do not run on <code>--from-stdin</code>. Spelling findings fixed 25 November; 17 CLI regression cases. Green, primer no effect.",
        "Decide issue 9053 (is stdin support wanted for docstyle?) before reviewing; out of the priority list until then.",
    ),
    11870: (
        "review",
        "green",
        "confirmed",
        "New, 303 lines by mvanhorn for your issue 4933 (enhancement, milestone 4.2.0): <code>use-set-for-membership</code> now fires for any provably hashable elements, not only literals. Primer adds 318 (home-assistant 262, astropy 18, black 16, ansible 10), mostly tuples of named constants like <code>e.errno in (errno.ENOENT, errno.ELOOP)</code>; you commented that devs use tuples by default. Optional extension, so only opted-in users see them.",
        "Review: decide whether named-constant tuples should count; it is an opt-in extension.",
    ),
    11875: (
        "review",
        "green",
        "confirmed",
        "New, 117 lines by mvanhorn for issue 7934 (FP, 1 reaction): <code>missing-function-docstring</code> on methods overriding a subscripted generic base (<code>Base[T]</code>) when astroid cannot infer the subscript. Uses the shared ancestor helper. Green; primer removes 63 (sentry 50, poetry-core 8, home-assistant 4, psycopg 1).",
        "Review: high primer impact.",
    ),
    11663: (
        "author",
        "astroid",
        "confirmed",
        "219 lines by wesleybl for issue 11651 (FP): <code>no-self-argument</code>, "
        "<code>no-method-argument</code> and others on <code>zope.interface.Interface</code> "
        "subclasses, whose base type is not a subclass of <code>type</code>. On 23 October the "
        "author moved the fix to astroid #3442 (a class statement infers to the factory's result); "
        "this PR now waits on that one and on an astroid release.",
        "Review astroid #3442 first; this PR then shrinks to tests or closes.",
    ),
    11690: (
        "author",
        "changes",
        "confirmed",
        "New, 24 lines by agustin18 for issue 9986 (Regression FP): <code>unbalanced-dict-unpacking</code> on <code>.items()</code> of a dict held in an instance attribute or defined in another scope. Green, full coverage, primer clean. 18 November: Pierre requested changes (adds both false positives and false negatives), pushed functional test cases on the branch (CI now red on purpose), asked whether astroid 3392 (len constraints, Pierre) is the right fix, and will merge #11846 first so the branch must rebase. 20 November: agustin18 agreed scope is the wrong condition (the four missed cases are never-mutated dicts) and will rework it.",
        "Wait for agustin18 to rebase on #11846 and make the pushed tests pass, or move to astroid 3392.",
    ),
    11683: (
        "review",
        "ready",
        "confirmed",
        "New, 18 lines by udsy19 for issue 3808 (FP): <code>unnecessary-lambda</code> on "
        "<code>lambda: (datetime.utcnow() + delta).isoformat()</code>, where the call sits inside "
        "the receiver. Green, full coverage, primer only astropy noise.",
        "Review.",
    ),
    11694: (
        "review",
        "ready",
        "confirmed",
        "25 lines by agustin18 for issue 8145 (FP, 2 reactions): <code>undefined-variable</code> "
        "on <code>def meth(self) -&gt; Foo</code> in a class defined inside a function, with "
        "postponed annotations. Green, primer only astropy noise. You are reviewing it (25 October). "
        "It also passed the whole functional test of #11736 (its account is back). A third PR "
        "for the same bug, #11759, opened on 29 October.",
        "Finish the review; close #11759 as a duplicate.",
    ),
    11695: (
        "review",
        "ready",
        "confirmed",
        "New, 30 lines by agustin18 for issue 4993 (FP, 2 reactions): <code>unused-import</code> on "
        "<code>import gettext</code> used in a method annotation when the class later defines a "
        "<code>gettext</code> property. Green, primer only astropy noise. Uses "
        '<code>getattr(n, "fromlineno")</code> (AGENTS.md) and a module-wide <code>lookup</code> '
        "heuristic.",
        "Review; ask for isinstance and a narrower condition.",
    ),
    11660: (
        "review",
        "ready",
        "confirmed",
        "281 lines by agustin18 for issue 9642 (FN): <code>possibly-used-before-assignment</code> missed a name defined only in a loop body that may never run. Pushed 18 October: full patch coverage now, 43/43 green, primer clean. 9 December the author pushed again (02:12): still green, primer no effect.",
        "Review.",
    ),
    11461: (
        "review",
        "ready",
        "confirmed",
        "136 lines by agustin18 (FP): <code>invalid-overridden-method</code> when a property "
        "overrides <code>Enum.value</code>. The run was released; 48/48 green, full coverage, "
        "primer only astropy noise.",
        "Review.",
    ),
    11661: (
        "review",
        "green",
        "confirmed",
        "85 lines by shan3520 for issue 7538 (FP): <code>used-before-assignment</code> when a branch of a nested conditional expression uses a name its test binds with a walrus. 43/43 green. 9 November: new commit merging the walrus branches (complexity limit); 43/43 green. 17 November: shan3520 pinged you: since the PR opened, a walrus that an <code>and</code>/<code>or</code> may skip no longer counts as always assigned, and the statement-limit fix. Green. 28 November: shan3520 asked jacobtylerwalls (used-before-assignment author) to look.",
        "Review, or leave it to jacobtylerwalls, who was asked on 28 November.",
    ),
    11205: (
        "review",
        "rebase",
        "confirmed",
        "Issue 7572 (enhancement, Good first issue): pyreverse <code>--theme</code> option for dark-mode diagrams. 2 December you pushed your follow-ups (6388fd163): Mermaid frontmatter at the current indent, default dot output byte-identical to before, and a revert of the author's shared <code>get_inferred_name</code> helper. Only the <code>pylint</code> job is red: R0801 similar lines, the duplicated Slice-name guard in async_checker/typecheck. #11817 (astroid 4.4.1) merged 2 December and closed 11609, so the guard is no longer needed. Milestone 4.3.0. 9 December main merged #11952 (shared context-manager name fallback), which removes the duplicated Slice guard: the latent R0801 is gone on main.",
        "Rebase on main (R0801 fixed there), then merge.",
    ),
    11645: (
        "review",
        "green",
        "confirmed",
        "Issue 9641 (FP): <code>used-before-assignment</code> for a walrus bound in one decorator and used in a later stacked decorator. 7 November: a commit covering the decorator fallback branches and a merge of main. Now all green including <code>codecov/patch</code>; primer no effect. 10 November: agustin18 asked you directly for another look (tests in, main merged, 43 checks green).",
        "Re-review now: the author asked you by name and everything is green.",
    ),
    11545: (
        "review",
        "CI running",
        "confirmed",
        "Run released on 4 October, 42 checks green so far. 41 lines, progress on issue 10423 "
        "(subscription checks look at every inferred class).",
        "Review when CI and the primer finish.",
    ),
    11396: (
        "review",
        "primer check",
        "confirmed",
        "Released and green (49/49), 50 lines. The primer reports about 190 changed or new lines on "
        "ansible, django and astropy, far more than a <code>pass</code> exemption should move.",
        "Read the primer comment before the diff: check the new messages are base drift, not the change.",
    ),
    11428: (
        "review",
        "primer check",
        "confirmed",
        "48/48 green, 114 lines, no review. The primer changes 12 astropy messages and adds 3 on astropy "
        "and music21.",
        "Review with the primer comment open; the 3 new messages decide it.",
    ),
    11480: (
        "review",
        "ready",
        "confirmed",
        "48/48 green, 113 lines. The primer drops 4 django <code>method-hidden</code> false positives, "
        "the exact case of the issue.",
        "Review. Clean primer, confirmed issue.",
    ),
    11833: (
        "review",
        "docs",
        "confirmed",
        "New (16 November), docs only by aryankinha (refs issue 7100): the <code>cell-var-from-loop</code> bad example printed five <code>Hello, Michael!</code> for six alpha names (wrong count) while its comment talks about <code>Not-A-Name</code>. Now the input ends with <code>Not-A-Name</code>, which the <code>isalpha()</code> filter drops, so the five greetings print <code>Hello, Not-A-Name!</code>, matching the comment (checked by hand). Same input in both good examples, duplicate <code>Terry</code> removed; <code>other</code> fragment. CI not held. Diff read: docs only, ASCII.",
        "Review and merge: correct, one-minute read.",
    ),
    11834: (
        "approve",
        "held",
        "confirmed",
        "New (16 November), 470 lines by MohamedIlzam (first PR) for issue 7361 (enhancement, Help wanted, open since 2022; no other PR): pyreverse <code>--all-derived</code> / <code>-D</code> adds every direct and indirect subclass of the classes selected with <code>-c</code>. Builds a reverse-inheritance index over the analysed project (<code>_build_derived_index</code>, skips <code>InferenceError</code> and non-class bases), walks only descendants of the selected classes (no siblings), dedups diamond inheritance; docs, fragment and tests (unit plus CLI). Diff read 17 November: no CI or config files, no risky calls, ASCII only. New option with a one-letter short flag: <code>-D</code> must not clash with existing pyreverse shorts. Runs held (3 checks).",
        "Approve the runs at 901de4359, then review: new option, check the <code>-D</code> short flag and the index cost on big projects.",
    ),
    11835: (
        "review",
        "green",
        "confirmed",
        "New (16 November), 80 lines by unaltolga (first PR) for issue 5823 (FP, dataclasses, open since 2022; no other PR): <code>super-with-arguments</code> is no longer emitted in a <code>@dataclass(slots=True)</code> class when <code>py-version</code> is below 3.14, because before 3.14 the class that decorator returns is a new class and argument-less <code>super()</code> breaks there (fixed in CPython 3.14). Helper <code>_is_slots_dataclass</code> (Call decorator with <code>slots</code> keyword whose <code>bool_value()</code> is True) and a <code>_py314_plus</code> flag in <code>open()</code>; two functional tests (py-version 3.13 and 3.14). Diff read 17 November: no CI or config files, no risky calls, ASCII only. Runs held (3 checks). 17 November: runs approved; CI green, codecov ok, primer no effect.",
        "Review and merge: correct and small, green.",
    ),
    11838: (
        "review",
        "green",
        "confirmed",
        "New (17 November), 150 lines by cleoanka (first PR) for issue 7391 (labelled enhancement, fragment says false negative): <code>modified-iterating-list/set/dict</code> now also fire when the iterated object is an attribute like <code>self.items</code> and the loop modifies that same attribute; compares <code>as_string()</code> of the two expressions. Only one attribute level (<code>a.b</code>, not <code>a.b.c</code>). cleoanka opened five pylint PRs and one astroid PR between 10:46 and 15:53 UTC on 17 November, plus analysis comments on old issues; same style throughout (likely tool-assisted). Each is small with tests. Diff read 17 November: no CI or config files, no risky calls, ASCII only (an en dash in a doc link). Runs held (3 checks). 17 November CI: green. Primer adds 5 <code>modified-iterating-list</code>: ansible <code>sys.meta_path.remove</code>/<code>sys.path_hooks.remove</code> while iterating them (true positives: skips the next hook); music21 <code>self._notes.remove(n)</code> followed by <code>return</code> (2, harmless: loop ends right away; plain names already get the same message, so consistent) and <code>spines</code> in spineParser (check); pandas L505 noise.",
        "Review: ansible hits are real bugs; the remove-then-return hits are the existing behaviour, not new.",
    ),
    11839: (
        "approve",
        "held",
        "confirmed",
        "New (17 November), 178 lines by cleoanka (first PR) for issue 4586 (enhancement, 2021): new check <code>star-arg-unpacking-after-keyword-arg</code> (W1118, HIGH confidence) for <code>f(y=2, *args)</code>, where the unpacked values bind positionally before the keyword; compares positions of the first keyword and each <code>Starred</code> arg in <code>visit_call</code>. Docs with fruit example. New message: needs a maintainer yes on name, id and default-on (W, in the typecheck checker). cleoanka opened five pylint PRs and one astroid PR between 10:46 and 15:53 UTC on 17 November, plus analysis comments on old issues; same style throughout (likely tool-assisted). Each is small with tests. Diff read 17 November: no CI or config files, no risky calls, ASCII only (an en dash in a doc link). Runs held (3 checks).",
        "Approve the runs at 49e5e829d, then decide: new default-on warning; name and W1118 ok?",
    ),
    11840: (
        "review",
        "green",
        "confirmed",
        "New (17 November), 170 lines by cleoanka (first PR) for issue 8687 (FP): <code>arguments-differ</code> and <code>invalid-overridden-method</code> no longer fire when a plain method implements a <code>Protocol</code> property annotated to return <code>Callable</code> (also inside <code>Optional</code>/<code>Union</code>/<code>|</code>). Matches the annotation by name (<code>Callable</code>), not by inference, so an alias of Callable is missed (safe direction). cleoanka opened five pylint PRs and one astroid PR between 10:46 and 15:53 UTC on 17 November, plus analysis comments on old issues; same style throughout (likely tool-assisted). Each is small with tests. Diff read 17 November: no CI or config files, no risky calls, ASCII only (an en dash in a doc link). Runs held (3 checks). 17 November CI: green, primer no effect.",
        "Review and merge: narrow FP fix, green, no primer effect.",
    ),
    11841: (
        "review",
        "changes",
        "confirmed",
        "New (17 November), 251 lines by cleoanka (first PR) for issue 5780 (FN, used-before-assignment, 2022): a name defined in an <code>except</code> handler and also used inside it was consumed there, so a later use after the <code>try</code> was never checked. New <code>get_uncertain_except_definitions</code> on the consumer re-checks an already-consumed name when all its definitions are in except blocks that may not have run; keeps <code>possibly-used-before-assignment</code> and the confidence for if-guarded definitions (second commit). Touches the used-before-assignment core, the most fragile checker: needs the primer. cleoanka opened five pylint PRs and one astroid PR between 10:46 and 15:53 UTC on 17 November, plus analysis comments on old issues; same style throughout (likely tool-assisted). Each is small with tests. Diff read 17 November: no CI or config files, no risky calls, ASCII only (an en dash in a doc link). Runs held (3 checks). 17 November CI: green, but the primer adds two false positives. django <code>utils/encoding.py</code> L230: <code>path</code> is a parameter, reassigned in the <code>except</code> handler and read in <code>else</code>: always defined. home-assistant <code>recorder/core.py</code> L1002: <code>new_schema_status</code> is assigned in the <code>try</code> body and read in <code>else</code>, which only runs when the try body completed. The new re-check ignores definitions outside the except handlers (parameters, the try body) and the <code>else</code> clause. 18 November: no review posted yet, so the author does not know: it is your move.",
        "Request changes: both primer hits are false positives (a parameter, and a try-body definition read in else); ask for them as functional tests.",
    ),
    11842: (
        "review",
        "green",
        "confirmed",
        "New (17 November), 182 lines by cleoanka (first PR), refs issue 5159 (dataclass tests, Help wanted): <code>dangerous-default-value</code> now checks dataclass fields, including <code>field(default=...)</code> (field inferred from <code>dataclasses</code>/pydantic modules via astroid <code>DATACLASS_MODULES</code>), skipping <code>ClassVar</code> and <code>default_factory</code>. For a stdlib dataclass a list/dict/set default already raises <code>ValueError</code> at class creation, so this mostly catches a crash early; pydantic/attrs-style classes copy defaults, so a hit there could be a false positive. Imports from <code>astroid.brain</code> internals. cleoanka opened five pylint PRs and one astroid PR between 10:46 and 15:53 UTC on 17 November, plus analysis comments on old issues; same style throughout (likely tool-assisted). Each is small with tests. Diff read 17 November: no CI or config files, no risky calls, ASCII only (an en dash in a doc link). Runs held (3 checks). 17 November CI: green, primer no effect (so no pydantic hits in the primer).",
        "Review: FN, green, no primer effect.",
    ),
    11844: (
        "review",
        "running",
        "confirmed",
        "New (17 November), 1-line docs fix by farisbasha (first PR): the transform plugins guide linked <code>warnings.py</code> on the dead hg.python.org; now the GitHub 2.7 branch. Diff read 18 November: no CI or config files, no risky calls, ASCII only. Runs held (3 checks). 18 November: labelled (Documentation, Skip news) and 14 runs approved. The Changelog Entry Check failed because that run was held from before the Skip news label: stale, re-run it. Tests still running.",
        "Re-run the stale Changelog check, then merge when green.",
    ),
    11845: (
        "review",
        "running",
        "confirmed",
        "New (18 November), 90 lines by mmporong for issue 11843 (FP, filed by e-gebes the day before; no other PR): with positional-only parameters, <code>missing-type-doc</code> paired annotations with the wrong parameters, because <code>args_with_annotation</code> took the positional-only annotations out of the type-comment list. Now <code>_annotations_list</code> puts <code>posonlyargs_annotations</code> first so every list is aligned, and the posonly loop reads from that list. Six functional cases cover all of e-gebes's examples plus a type comment. mmporong also had astroid 3461 merged. Diff read 18 November: no CI or config files, no risky calls, ASCII only. Runs held (3 checks). 18 November: labelled (False Positive, Optional Checkers) and 8 runs approved; 32 checks green, 4 still running (primer pending). 18 November CI: green. Primer removes one flask <code>missing-type-doc</code> on <code>url_for(self, /, endpoint: str, ...)</code>: <code>endpoint</code> is annotated, so a fixed false positive.",
        "Review and merge: green, primer shows the fixed FP.",
    ),
    11847: (
        "review",
        "green",
        "confirmed",
        "New (18 November), 40 lines by unaltolga for issue 9080 (FP): <code>assignment-from-no-return</code> is no longer emitted for a call to a method of a <code>Protocol</code> class (added to <code>_is_ignored_function</code>). Primer removes one ansible hit: <code>self.get_option(...)</code> where <code>get_option</code> is a <code>...</code> stub on the <code>_ConfigurablePlugin</code> protocol: a real false positive. Watch: a protocol method with a concrete default body that really returns None is now skipped too (rare). Diff read 18 November: no CI or config files, no risky calls, ASCII only. CI ran without approval: green.",
        "Review and merge: one-line guard, primer shows the fixed FP.",
    ),
    11848: (
        "review",
        "green",
        "confirmed",
        "New (18 November), docs only by VanshajPoonia: new section in the plugins how-to on giving a reporter plugin options (register an option-only checker, read <code>self.linter.config</code>), linked from the output docs. Diff read 18 November: no CI or config files, no risky calls, ASCII only. Runs held (3 checks).  19 November: runs approved at 957ad9963 (6), CI running. 19 November: all green except Changelog Entry Check: the approved run carries the opened-event payload, before Skip news was added. Docs only.",
        "Review the docs; re-run or ignore the changelog check (Skip news is set).",
    ),
    11851: (
        "approve",
        "held",
        "confirmed",
        "New (18 November), 70 lines by 60507 (first PR) for issue 9315 (FN; no other PR): <code>modified-iterating-list/dict/set</code> now also fire on inferred <code>Instance</code>s of list/dict/set subclasses (e.g. <code>glob.glob()</code>), via three near-identical <code>_is_list/_is_dict/_is_set</code> helpers (<code>is_subtype_of</code>). Diff read 19 November: no CI or config files, no risky calls, ASCII only. Two <code>assert infer_val is not None</code> in checker code; the three helpers could be one. Runs held (7).",
        "Approve the runs at 3424bc826, then review: primer decides (new hits on inferred lists can be noisy).",
    ),
    # ---- approve the workflow run ----------------------------------------
    12127: (
        "approve",
        "AI ready",
        "fp",
        "unnecessary-dunder-call on descriptor __get__/__set__/__delete__ (pluggy getattr_static). Closes #8265. AI review 22 December (review-12127.md): approve + dead lambda-exception entries nit.",
        "Approve runs, post review-12127.md, merge; backport label already set.",
    ),
    12115: (
        "approve",
        "held",
        "feature",
        "New by k9ddo for issue 5391: consider-using-f-string suggests intermediate variables for multiline conversions. recommendation_checker.py +10/-5. Overlaps 12116 (same checker, same author). Diff read 22 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review with 12116.",
    ),
    12112: (
        "approve",
        "held",
        "fn",
        "New by mayoka0 (6th PR in a day, likely AI-generated) for issue 1925: too-many-function-args on namedtuple and NamedTuple calls. typecheck.py +31, functional test 107 lines. Diff read 22 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review (check primer).",
    ),
    12118: (
        "approve",
        "held",
        "bug",
        "New by parabol123654: literal-comparison message named the wrong operator. comparison_checker.py +3/-1, functional test. No linked issue. Diff read 22 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review.",
    ),
    12116: (
        "approve",
        "held",
        "feature",
        "New by k9ddo for issue 8969: extend consider-using-f-string to string concatenations (literal on both sides). recommendation_checker.py +40. Likely noisy on real code; primer decides. Diff read 22 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review (primer volume).",
    ),
    12120: (
        "approve",
        "held",
        "fp",
        "New by arturict: unnecessary-dunder-call false positive on type(obj).__x__ and obj.__class__.__x__. dunder_methods.py +12, functional test. No linked issue. Diff read 22 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review.",
    ),
    12123: (
        "approve",
        "held",
        "bug",
        "New by amalsaidov: pyreverse showed quoted (string) annotations as str. pyreverse utils.py +18, mmd test. No linked issue. Diff read 22 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review.",
    ),
    12124: (
        "approve",
        "held",
        "fn",
        "New by n0-0ne-0 for issue 10476: assignment-from-no-return / assignment-from-none false negative. typecheck.py +22/-7, functional test. Diff read 22 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review (check primer).",
    ),
    12125: (
        "approve",
        "held",
        "maintenance",
        "New by TaylorFourier: regression test only for issue 8001 (dataclass overriding its first inherited field keeps arguments-out-of-order right). Two test files, no code. Diff read 22 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review; skip-news.",
    ),
    11942: (
        "approve",
        "held",
        "feature",
        "New (8 December), 576 lines by Valexander7 (first PR) for issue 9977 (no other PR): <code>wrong-import-order</code>/<code>ungrouped-imports</code> now follow custom isort sections (e.g. <code>PLATFORMS</code>) when the project config defines them, via <code>isort.place_module</code>. Large change to the imports checker with new config-dependent behaviour. Diff read 8 December: no CI or config files, no risky calls, ASCII only. Runs held. Runs approved 10 December. Pushed again 10 December 01:32, so runs held again. The previous run's primer: new <code>wrong-import-order</code> messages in pandas (its custom isort sections). New head 93ab1ef14 ran green 10 December (approved). Primer (last posted for f620ab9): 3 new <code>wrong-import-order</code> in pandas, all from pandas' own isort sections (pre_core, dtypes, post_core), so the PR now honours them; 3 <code>ungrouped-imports</code> removed. Author pushed 21 December (401727782) and marked ready: isort skips and import-block boundaries (TYPE_CHECKING guard starts new ordering context). Interdiff imports.py +43/-5, tests +64, read clean. Runs held.",
        "Approve the runs, then review.",
    ),
    12110: (
        "approve",
        "held",
        "bug",
        "New by mayoka0, closes 2145: duplicate-code report ambiguous when the same module appears under distinct paths. symilar.py +29/-5, unit tests. Diff read 21 December: clean, ASCII only, no CI or config files. Part of a burst (21 December, 00:49-05:48): mayoka0 opened 4 PRs, plalwani5 3 pylint + 3 astroid in the same minute; check for AI-generated churn. Runs held.",
        "Approve the runs, then review.",
    ),
    12109: (
        "approve",
        "held",
        "fp",
        "New by plalwani5, closes 9162 (consider-using-with regression on ExitStack, Discussion label): accept <code>stack.enter_context(...)</code> on a caller-supplied ExitStack. refactoring_checker.py +11/-4. Diff read 21 December: clean, ASCII only, no CI or config files. Part of a burst (21 December, 00:49-05:48): mayoka0 opened 4 PRs, plalwani5 3 pylint + 3 astroid in the same minute; check for AI-generated churn. Runs held.",
        "Approve the runs, then review.",
    ),
    12106: (
        "approve",
        "held",
        "bug",
        "New by mayoka0, closes 8315 (same-named packages share astroid cache): per-file reorders sys.path and evicts astroid cache entries of other package roots, clears <code>MANAGER._mod_file_cache</code> and private astroid <code>_find_spec</code>/<code>_SPEC_FINDERS</code> caches. Only when several package roots. pylinter.py +30, unit tests +140. Diff read 21 December: clean, ASCII only, no CI or config files. Part of a burst (21 December, 00:49-05:48): mayoka0 opened 4 PRs, plalwani5 3 pylint + 3 astroid in the same minute; check for AI-generated churn. Touches astroid private internals; perf cost on multi-root runs.",
        "Approve the runs, then review with care (design: private astroid API, cache thrash).",
    ),
    12105: (
        "approve",
        "held",
        "bug",
        "New by mayoka0, refs 4961: unpacking-non-sequence message no longer shows an empty module location. variables.py +1/-1. Diff read 21 December: clean, ASCII only, no CI or config files. Part of a burst (21 December, 00:49-05:48): mayoka0 opened 4 PRs, plalwani5 3 pylint + 3 astroid in the same minute; check for AI-generated churn. Runs held.",
        "Approve the runs, then review (tiny).",
    ),
    12104: (
        "approve",
        "held",
        "fn",
        "New by mayoka0, closes 2835 (FN, Needs PR): possibly-used-before-assignment for names defined in try and used after an except that falls through. variables.py +95/-36, changes expected output of 3 existing tests (issue85, issue2615, wrong_import_position). Diff read 21 December: clean, ASCII only, no CI or config files. Part of a burst (21 December, 00:49-05:48): mayoka0 opened 4 PRs, plalwani5 3 pylint + 3 astroid in the same minute; check for AI-generated churn. Runs held.",
        "Approve the runs, then review (primer: new emissions, check FP risk).",
    ),
    12103: (
        "approve",
        "held",
        "fp",
        "New by mayoka0, closes 9183: no-member on synthesized dataclass <code>__dataclass_fields__</code>/<code>__dataclass_params__</code>. typecheck.py +14. Diff read 21 December: clean, ASCII only, no CI or config files. Part of a burst (21 December, 00:49-05:48): mayoka0 opened 4 PRs, plalwani5 3 pylint + 3 astroid in the same minute; check for AI-generated churn. Runs held. Arguably belongs in astroid's dataclass brain.",
        "Approve the runs, then review (astroid brain instead?).",
    ),
    12101: (
        "approve",
        "held",
        "fn",
        "TohruSu, part 2 of closed 11775, refs 9633: possibly-used-before-assignment for <code>x += 1</code> / <code>del x</code> after a one-branch assignment; your helper refactor included (Co-authored-by). variables.py +31/-5. Fragment typed bugfix but is a false negative. Diff read 21 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review (primer: new emissions).",
    ),
    12102: (
        "approve",
        "held",
        "fp",
        "TohruSu, part 1 of closed 11775 (split as you asked), closes 9633: undefined-variable / used-before-assignment after <code>if \"name\" not in globals(): name = ...</code>. variables.py +56, functional test. Diff read 21 December: clean, ASCII only, no CI or config files. Runs held. Your 11775 notes apply.",
        "Approve the runs, then review.",
    ),
    11826: (
        "approve",
        "held",
        "confirmed",
        "New (14 November), 44 lines by umrndem (first PR) for issue 10143 (question/docs, \"List of rules requiring file traversal\"): new <code>checks-across-modules</code> section in <code>usage/run.rst</code> listing <code>cyclic-import</code> and <code>duplicate-code</code>, how to run them on the whole package, and how to skip them for changed-file runs, with a clear warning that the list is not exhaustive (inference reads other modules too). Linked from the FAQ and the generated features page (via <code>doc/exts/pylint_features.py</code>). Has an <code>other</code> fragment with Refs. Diff read 14 November: docs only, ASCII. Check: the CI already builds the docs; whether the features-page sentence belongs at the top of every generated page. 15 November CI at 24de45fc8: green, docs build passes. 5 December you asked for an exhaustive list; the author checked every bundled checker: only <code>cyclic-import</code> and <code>duplicate-code</code> aggregate across files. Scope made explicit, non-exhaustive wording removed, a <code>no-member</code> example added for inference reading imported modules. New commits since: diff re-read 6 December, docs only (the Python file touched is the Sphinx extension text), ASCII. Runs held. Runs approved 6 December: green. 7 December you requested changes: the new section is placed and weighted oddly in the 'pylint features' page; you asked for a human-written rework that fits the whole documentation. 8 December 09:05 the author reworked it: features-page link removed, guidance moved next to the cyclic-import and duplicate-code message details, the run and FAQ pages (+44/-2, 5 .rst files, plus a fragment). Diff read 8 December: docs only, no risky content. Runs held again after the push. Runs approved 9 December. Green 9 December. Author merged main 20:56 keeping both duplicate-code doc sections, after Pierre's change request; readthedocs pending. Merge of main 13 December (c48abf077), doc only, read clean; runs held. Runs approved 14 December. CI green 15 December. Author pushed 20 December (44428b78c): per-check pointers in cyclic-import and duplicate-code details, \"third-party plugins may add more\" instead of not-exhaustive warning. Docs only, read clean. Runs held. Your draft predates the push.",
        "Approve the runs, re-check draft against the push.",
    ),
    12077: (
        "approve",
        "held",
        "fp",
        "New by shahdevansh, refs 7911: line-too-long suppression drops an inline comment from the length. format.py +44/-7. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 18 December. 18 December failures are git checkout exit 128 (runner), not the change. Author force-pushed 20 December (50d3f908b): keep_inline_comment only when the directive disables, rfind the '#' before 'pylint:', new cases (pragma, issue ref, enable). Full diff re-read 21 December, clean. Runs held again.",
        "Approve the runs, then review.",
    ),
    12100: (
        "approve",
        "held",
        "fn",
        "New by aaditaggarwal26 for issue 8923 (FN, Needs PR; hereiszepedro claim 5 December expired, said in body): redefined-outer-name now fires when a dummy name like _ shadows an import (gettext _). variables.py +5/-1, functional test. Primer per author: Django +13 (all gettext _), stdlib +1 argparse. Diff read 21 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review (check primer).",
    ),
    12084: (
        "approve",
        "held",
        "fp",
        "New by Tuhin-SnapD for issue 11910 (claimed same day): unbalanced-tuple-unpacking when the called function returns sequences of different lengths on different paths (jnp.split). variables.py +15/-0, test. Author asks for the run approval. Diff read 19 December: clean, ASCII only, no CI or config files. Runs held. Author asks 20 December what else is needed before it lands.",
        "Approve the runs, then review.",
    ),
    11858: (
        "approve",
        "held",
        "confirmed",
        "New, 74 lines by a3ylf for issue 8050 (bug): an extensionless script named like its parent directory is not linted. Fix in <code>expand_modules</code>, unit test plus a CLI test that runs <code>python -m pylint</code> in a subprocess (same as existing tests). Diff read 29 November: no CI or config files, no risky calls, ASCII only. Runs held. Diff read 19 December: clean, ASCII only (11858: subprocess only runs python -m pylint in a test). a3ylf rebased 19 December and kept the namespace-shadow guard; diff re-read, only context changed. Runs held again on ad8408542. p0oru tested on Windows 20 December: fixes the extensionless script case.",
        "Approve the runs, then check your draft against the rebased version.",
    ),
    12073: (
        "approve",
        "held",
        "feature",
        "New by hybridBangali for issue 8693: new redundant-type-conversion (R1740) refactoring check; also touches imports.py and utils.py. +265/-23. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held. worstwoof 19 December: false positive on one-argument round(x) and math.ceil/floor/trunc (__round__ need not return int). Author pushed 20 December (7d41ccd6c): rounding check restricted to exact numeric argument types, answering worstwoof. Runs held.",
        "Approve the runs, then review (new check).",
    ),
    12069: (
        "approve",
        "held",
        "bug",
        "New by barust-a for issue 7957: preferred-modules used a substring match (re:regex flagged). imports.py +22/-6. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 18 December. barust-a force-pushed 20 December (ec79a554f): match the module or its submodules (mod == k or startswith k.), os.path:pathlib now flags from os.path import join; full diff re-read, clean. DebasishKaran-1 tested before/after. Runs held.",
        "Approve the runs, then review.",
    ),
    12089: (
        "approve",
        "held",
        "fp",
        "New by xerxes0001 for issue 10074: await-outside-async (E1142) ignored comprehension scopes (FP and FN). typecheck.py +18/-1, unit test only (no functional test). Diff read 20 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review (ask for a functional test).",
    ),
    12088: (
        "approve",
        "held",
        "fp",
        "New by beaterai for issue 5889: try-except-raise when a later handler would catch the raised exception through another base (diamond inheritance). exceptions.py +21/-0, tests. Diff read 20 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review.",
    ),
    12087: (
        "approve",
        "held",
        "fn",
        "New by beaterai for issue 8495: possibly-used-before-assignment when a nested function reading a captured name is called before the enclosing function binds it. variables.py +48/-0, tests +78. Diff read 20 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review (check primer: new emissions).",
    ),
    12086: (
        "approve",
        "held",
        "fn",
        "New by SynthReaper for issue 3641: undefined-variable missed for a method referencing its own name in its decorators (@prop.getter def prop). variables.py +6/-1, tests +50. No fragment. URL only in a test comment. Diff read 19 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs; ask for a fragment.",
    ),
    11951: (
        "approve",
        "held",
        "confirmed",
        "New (9 December), +64/-26 by NieZhuZhu for issue 7853 (FP): <code>assignment-from-none</code>/<code>assignment-from-no-return</code> were decided on the first inferred call target; with a conditional picking between a function returning None and one returning a value, it warned. Now checks every inferred target and warns only when all agree. Removes false positives. Diff read 9 December: no CI or config files, no risky calls, ASCII only. Runs held. Runs approved 10 December. CI green 10 December (CodSpeed noise). Primer: 1 <code>assignment-from-none</code> false positive removed in sentry. Diff read 19 December: clean, ASCII only (11858: subprocess only runs python -m pylint in a test).",
        "Review (FP, 4.3.0; backport candidate).",
    ),
    11883: (
        "approve",
        "held",
        "confirmed",
        "New, 246 lines by saruk-vedant for issue 8460 (Configuration, Good first issue): <code>store_true</code> options ignore <code>false</code> in ini/toml config. Earlier attempts 10903 and 11540 were closed on 4 October; this is the only open one. Config functional tests for true/false/invalid. Diff read 29 November: no CI or config files, no risky calls, ASCII only. Runs held. Diff read 19 December: clean, ASCII only (11858: subprocess only runs python -m pylint in a test).",
        "Approve the run, then review against the reasons 10903/11540 were closed.",
    ),
    11859: (
        "approve",
        "held",
        "confirmed",
        "New, 395 lines by Y2XNishan for issue 945 (bug, Minor): <code># pylint: disable=wrong-spelling-in-comment</code> on a trailing comment does not suppress the message for that comment. Touches <code>message_state_handler</code> and <code>file_state</code>: core pragma handling, big for a Minor issue. Diff read 29 November: no CI or config files, no risky calls, ASCII only. Runs held. Diff read 19 December: clean, ASCII only (11858: subprocess only runs python -m pylint in a test).",
        "Approve the run, then review carefully: core pragma state.",
    ),
    11869: (
        "approve",
        "held",
        "confirmed",
        "Trusted (grayjk). Issue 9058 (High priority, 22 reactions): no <code>too-many-instance-attributes</code> on dataclasses and NamedTuple classes without public methods. Option 1 from 9058 (your pick). chrikrah approved 26 November after the description was fixed to match the code; an inherited public method is not counted, documented in <code>details.rst</code>. Diff read 29 November: no CI or config files, no risky calls, ASCII only. Runs held. Diff read 19 December: clean, ASCII only (11858: subprocess only runs python -m pylint in a test).",
        "Approve the run; merge when green (4.2.0 ride-along).",
    ),
    12076: (
        "approve",
        "held",
        "bug",
        "New by erkekin: pre-processable option abbreviations matched non-prefixes (option_name[:to_match]). config/utils.py +16/-1, test. No fragment. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held. Runs approved 18 December. Author pushed 18 December: the fragment you asked for (interdiff read, fragment only). Runs held again.",
        "Approve the runs, then review.",
    ),
    12079: (
        "approve",
        "held",
        "maintenance",
        "New by shaurya-8055 for issue 10670: regression test only (too-many-function-args on a C type __new__, fixed by astroid 3238 in 4.4.0). Test +33 and a false_positive fragment for a fix pylint did not make. URL only in the test docstring. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs; ask to drop the fragment (skip news), then merge.",
    ),
    12078: (
        "approve",
        "held",
        "fn",
        "New by shahdevansh for issue 8012: str.format count through the highest positional index ('{1}'.format(20)). strings.py, utils.py +70/-26; non-ASCII only in a test string. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review.",
    ),
    12072: (
        "approve",
        "held",
        "feature",
        "New by hybridBangali for issue 3087: new used-global-in-annotation message instead of used-prior-global-declaration. +125/-3, doc pages. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review (new message: naming, primer).",
    ),
    12071: (
        "approve",
        "held",
        "feature",
        "New by Sinan53x for issue 4043: new spelling-ignore-line-rgx option. spelling.py +82/-0, all-options.rst regenerated. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review (new option).",
    ),
    12066: (
        "approve",
        "held",
        "doc",
        "New by abdullahjdev: output docs message format and example updated (pre-1.0 text). output.rst +8/-18. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then quick review.",
    ),
    12065: (
        "approve",
        "held",
        "doc",
        "New by abdullahjdev: tutorial console output updated for pylint 4. doc/tutorial.rst +8/-25. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then quick review.",
    ),
    12061: (
        "approve",
        "held",
        "fn",
        "New by barust-a: using-constant-test for t-strings (always true). basic_checker.py +26/-0, py314 test. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review.",
    ),
    12058: (
        "approve",
        "held",
        "fn",
        "New by git-abhijeet for issue 9519: argument checks missing for super().__init__ calls resolving to object.__init__. typecheck.py +174/-2; __import__ only inside functional test data. Diff read 18 December: clean, ASCII only, no CI or config files. Runs held.",
        "Approve the runs, then review (check primer).",
    ),
    12054: (
        "approve",
        "held",
        "fn",
        "New by mayoka0 for issue 9928: no-member for __annotations__ when py-version is below 3.10 (astroid adds a synthetic local). typecheck.py +142/-0 mostly tests. Diff read 16 December: clean, ASCII only, no CI or config files.",
        "Approve the runs, then review.",
    ),
    12050: (
        "approve",
        "held",
        "fn",
        "New by yxshee for issue 2620: no-member missed for a private (mangled) attribute defined only on a base class. typecheck.py +49/-3. Diff read 16 December: clean, ASCII only, no CI or config files.",
        "Approve the runs, then review (check primer).",
    ),
    12017: (
        "approve",
        "held",
        "feature",
        "New check W0408 shadowed-submodule-import (from .send import send in a package __init__ shadows the submodule). Closes 1077 (Needs PR). +161/-1, diff read clean.",
        "Approve runs, then review.",
    ),
    12011: (
        "approve",
        "held",
        "fp",
        "False negative: unused-argument when the parameter is reassigned before first read. Closes 3102. Changes too_many_locals and undefined_variable outputs. +215/-2, diff read clean.",
        "Approve runs, then review; check primer.",
    ),
    12015: (
        "approve",
        "held",
        "fp",
        "False negative: f-string-without-interpolation hidden when the literal is implicitly concatenated with an interpolated one. Closes 3857. Token-based. +123/-18, diff read clean.",
        "Approve runs, then review.",
    ),
    12018: (
        "approve",
        "held",
        "fp",
        "arguments-differ style FPs once any instance has a method replaced (astroid instance_attrs shared). Closes 7348. +211, diff read clean.",
        "Approve runs, then review.",
    ),
    11994: (
        'review',
        'green',
        'fp',
        'used-before-assignment FP when a later method or nested class shadows a name used in a method signature (annotation or default). Closes 4066. +58/-14, diff read clean. Runs approved 13 December evening. CI green 13 December evening.',
        'Review.',
    ),
    11990: (
        'review',
        'green',
        'confirmed',
        'New (12 December), +19/-4 by luxiaoyu070, closes 2483 (Bug): Google docstring <code>param (not a type): desc</code> raised both <code>missing-param-doc</code> and <code>missing-type-doc</code>; description now kept when the type is unrecognized. Diff read 13 December: no CI or config files, no risky calls, ASCII only. Runs held.  Runs approved 13 December. CI green 13 December.',
        'Review.',
    ),
    11993: (
        'review',
        'green',
        'fp',
        'New (13 December), +144/-11 by vinod-codes, closes 10371 (FN, Needs specification): with <code>check-str-concat-over-line-jumps</code>, implicit concatenation inside a call\'s own parentheses (<code>f("a"\n"b")</code>) was exempt like a deliberate <code>("a" "b")</code>; now only extra parentheses exempt it. Issue still marked Needs specification. Diff read 13 December: no CI or config files, no risky calls, ASCII only. Runs held.  Runs approved 13 December. New push 13 December a2d09cc45: test tuples only, read clean. Runs approved 13 December evening. CI green 13 December evening.',
        'Review.',
    ),
    11986: (
        'review',
        'green',
        'feature',
        'New (12 December), +161/-2 by zsramahi, closes 3297 (FN, Enhancement): <code>unused-variable</code> when a local is assigned in both arms of an if but read only in one. The <code>eval</code> in the diff is in a functional test file (linted, not run). Diff read 12 December: checker and tests only, no risky calls, ASCII only. Runs held.  Runs approved 13 December. CI green 13 December.',
        'Review.',
    ),
    11985: (
        'review',
        'green',
        'fp',
        "New (12 December), +98 by zsramahi, closes 7293 (FP): no <code>unexpected-keyword-arg</code> on <code>f(**options)</code> after <code>del options['old']</code> in direct dictionary unpacking. Diff read 12 December: checker and tests only, no risky calls, ASCII only. Runs held.  Runs approved 13 December. CI green 13 December.",
        'Review.',
    ),
    11984: (
        'retrigger',
        'red',
        'maintenance',
        "New (12 December), +4/-4 by zsramahi: renames temporary test modules <code>foo</code> so astroid's module cache does not leak them into later functional tests in the same worker. Tests only. Diff read 12 December: checker and tests only, no risky calls, ASCII only. Runs held.  Runs approved 13 December. Only Changelog Entry Check red: it ran before the Skip news label.",
        'Rerun the changelog check, then review.',
    ),
    11971: (
        'approve',
        'held',
        'feature',
        "New (10 December), +180/-25 by mayur-dhavan, closes 10630 (Enhancement): <code>dangerous-default-value</code> also for defaults reading <code>os.getenv</code>/<code>os.environ.get</code>/<code>os.environ[...]</code> (read once at definition). Extends an existing message's meaning: worth a design look. Diff read 11 December: only checker, tests and docs, no risky calls, ASCII only. Runs held.",
        'Approve the run, check the primer; decide whether W0102 should cover this or a new message (4.3.0).',
    ),
    11966: (
        'approve',
        'held',
        'feature',
        'New (10 December), +431/-8 by robin11030o, closes 8430 (Enhancement, Proposal): <code>consider-using-enumerate</code> also for a counter set to an int before a loop and incremented by 1 as first or last statement, only in the strict form from 8430 (no conditions, control flow or inner loops, counter unused elsewhere). Changes the message text to take an argument. New messages on existing code likely. Diff read 11 December: only checker, tests and docs, no risky calls, ASCII only. Runs held.',
        'Approve the run, check the primer, review (enhancement, 4.3.0).',
    ),
    11970: (
        'approve',
        'held',
        'fp',
        'New (10 December), +58 by joshazmy, no issue: no <code>looping-through-iterator</code> when the iterator is reassigned after the nested loop, before the outer loop uses it again. Diff read 11 December: only checker, tests and docs, no risky calls, ASCII only. Runs held.',
        'Approve the run, review (FP, 4.3.0).',
    ),
    11969: (
        'approve',
        'held',
        'fp',
        'New (10 December), +47/-3 by joshazmy, no issue: no <code>unnecessary-lambda</code> for a lambda assigned in a class body, since it is a method (binds <code>self</code>; <code>size = len</code> would not). Diff read 11 December: only checker, tests and docs, no risky calls, ASCII only. Runs held.',
        'Approve the run, review (FP, 4.3.0).',
    ),
    11968: (
        'approve',
        'held',
        'fp',
        'New (10 December), +183/-16 by joshazmy: follow-up to issue 9391 / PR 10275, <code>used-before-assignment</code> false positive for argument annotations of an inner function referring to names defined later in the outer scope. No open issue linked. Diff read 11 December: only checker, tests and docs, no risky calls, ASCII only. Runs held.',
        'Approve the run, check the primer, review (FP, 4.3.0).',
    ),
    11975: (
        'author',
        'red',
        'feature',
        'New (11 December), +239/-7 by ParthSharma-2, closes 1457 (High priority, FN: <code>duplicate-code</code> ignores duplicates inside one file). Adds opt-in <code>--scan-self</code>: each file is also compared with itself, pairs inside one hash bucket, overlapping ranges skipped. Also changes the report to singular "1 file". Off by default, so no primer effect expected; performance on big files to check. Diff read 11 December: only checker, tests and docs, no risky calls, ASCII only. Runs approved 12 December (31 runs over 4 PRs). CI 12 December: <code>pylint</code>, <code>documentation</code> (generated option docs not committed) and <code>codecov/patch</code> red. Primer no effect (opt-in option).',
        'Wait for the author (regenerate docs, coverage, lint) (High priority FN, 4.3.0).',
    ),
    11962: (
        'approve',
        'held',
        'fp',
        "New (10 December), +70/-5 by cansentay, closes 5794: names in a nested class's keyword arguments (<code>class Template(Base, nested=[Label])</code>) are looked up in the enclosing class body, like bases, so <code>undefined-variable</code>/<code>used-before-assignment</code> false positives stop; old <code>match nodes.Keyword(parent=ClassDef)</code> only covered direct names. Tests cover lambda, method and shadowing. Diff read 10 December: no CI or config files, no risky calls, ASCII only. Runs held (readthedocs red, likely fragment).",
        'Approve the run, check the primer, review (FP, 4.3.0).',
    ),
    11960: (
        'review',
        'green',
        'confirmed',
        'New (10 December), +231/-2 by ychampion for issue 9941 (FN): a name assigned in a <code>try</code> and also used inside that <code>try</code> was marked consumed, so a later use in the <code>except</code>/<code>finally</code> skipped the try-block uncertainty check and <code>used-before-assignment</code> was missed. Tracks the enclosing <code>Try</code> on the consumer and re-checks. New messages on existing code: wants a primer look. Diff read 10 December: no CI or config files, no risky calls, ASCII only. Runs held. CI green 10 December (approved). Primer: 12 new <code>used-before-assignment</code> (ansible 4, astropy 6, django 1). Spot-checked ansible <code>connection.py:197</code> (<code>sf</code> unbound if <code>socket()</code> raises), astropy <code>quantity.py:1800</code> (<code>as_quantity</code> unbound if <code>Quantity()</code> raises), django <code>base.py:389</code> (<code>pk</code> unbound if the iterator raises first): all true.',
        'Review (FN, 4.3.0): true hits, but 12 new errors on primer, so changelog should say it.',
    ),
    11956: (
        'author',
        'red',
        'confirmed',
        'New (9 December), +51/-5 by vinilpolepalli, no issue: when a class reuses <code>__slots__</code> from another class or a constant, <code>redefined-slots-in-subclass</code>, <code>class-variable-slots-conflict</code> and <code>invalid-slots-object</code> were attached to the node where the value was written, possibly in another module, so a disable in the checked class had no effect. Now reported on the checked class. Diff read 9 December: no CI or config files, no risky calls, ASCII only. Runs held. Runs approved 10 December. CI 10 December: tests green, primer no effect, only <code>codecov/patch</code> red (a new line or branch not covered).',
        'Wait for the author to cover the missing line (bug, 4.2.1 candidate).',
    ),
    11958: (
        'review',
        'green',
        'confirmed',
        'New (9 December), +170/-2 by driftwright (author of merged crash fix #11945) for issue 5671 (FP, only PR): <code>unbalanced-tuple-unpacking</code>/<code>unbalanced-dict-unpacking</code> used the length of an empty display (<code>items = []</code>) even when the same scope later grows it (<code>append</code>, <code>extend</code>, subscript assignment). Now the length is treated as unknown when the bound name is mutated in that scope; the approach suggested on the issue. Overlaps #11690 (agustin18, same checker, backport-labelled): review them together. Diff read 9 December: no CI or config files, no risky calls, ASCII only. Runs held. Runs approved 10 December. CI green 10 December (CodSpeed walltime noise). Primer: 6 <code>unbalanced-tuple-unpacking</code> false positives removed in astropy, more in pandas, none added.',
        'Review with #11690, merge (FP; 4.2.1 candidate, backport).',
    ),
    11953: (
        'author',
        'red',
        'feature',
        'New (9 December), +111/-17 by s-pace for issue 9873: new <code>implicit-reimport</code> (W0417) for <code>import a</code> in the same block as <code>import a.b</code> (which already binds <code>a</code>). Removes 9 such imports in pylint itself (touches async_checker, typecheck, variables, pylinter, ...), disables it in tests importing on purpose. Arguable: <code>import a</code> next to <code>import a.b</code> is often written on purpose for clarity; style message, wants a primer look and a naming/category opinion. Diff read 9 December: <code>urllib</code> only in the functional test, no CI or config files, ASCII only. Runs held. New check: 4.3.0. Runs approved 10 December. CI 10 December: generated docs not committed (<code>tox -e docs</code>: new message page missing), <code>pylint</code> and <code>codecov/patch</code> red. Primer: new <code>implicit-reimport</code> messages in ansible (6+).',
        'Wait for the author (regenerate docs, coverage); then decide whether the message is wanted.',
    ),
    11949: (
        'review',
        'green',
        'confirmed',
        'New (9 December), 48 lines by fonsecajohn (merged 11920, 11926; also 11941, 11943) for issue 8213: <code>isinstance(0, list[int])</code> raises TypeError at runtime but astroid infers <code>list[int]</code> to the plain class, so <code>isinstance-second-argument-not-valid-type</code> stayed silent; a subscript whose value infers to a class is now invalid. New messages: check the primer. Diff read 9 December: no CI or config files, no risky calls, ASCII only. Runs held. Runs approved 10 December. CI green 10 December (CodSpeed noise). Primer: 3 new messages in home-assistant, all true: <code>assert isinstance(devices, list[DeviceModel])</code> under <code>TYPE_CHECKING</code>, already carrying <code># type: ignore[misc]</code> for mypy.',
        'Review (FN, 4.3.0).',
    ),
    11948: (
        'author',
        'red',
        'confirmed',
        'New (8 December), 64/-32 lines by fitzss (first PR) for issue 9118: with <code>logging-format-style=new</code>, a <code>%</code>-style message (or <code>{}</code> under <code>old</code>) parses to zero placeholders, so <code>logging-too-many-args</code> fired. When the configured style finds none, the other style is tried. Trade-off: a real mismatch in a mixed codebase may now go unreported. Diff read 9 December: no CI or config files, no risky calls, ASCII only. Runs held. Runs approved 10 December. CI 10 December: <code>tests/config/test_argparse_config.py::test_logger_without_options</code> fails on every Python (<code>assert 0 == 2</code>): the fallback to the other format style hides the two messages that test expects. Primer: 1 <code>logging-too-many-args</code> removed in sentry.',
        'Wait for the author (test broken by the fallback; also the trade-off).',
    ),
    11941: (
        "approve",
        "held",
        "confirmed",
        "New (7 December), 5 lines, tests only, by fonsecajohn for issue 9270: <code>dataclass_with_field</code> fails when pydantic is installed (expects <code>import-error</code>); now <code>requires = pydantic</code> like the six tests. Side effect: the test no longer runs in CI without pydantic. Diff read 8 December: test files only. Runs held.",
        "Approve the run; decide if skipping without pydantic is OK (maintenance, any time).",
    ),
    11943: (
        'author',
        'red',
        'confirmed',
        'New (8 December), 43 lines by fonsecajohn (author of merged 11920, 11926) for issue 9908 (no other PR): with postponed annotations a string type alias (<code>Alias: TypeAlias = "list[T]"</code>) is inferred as <code>str</code>, so <code>x: Alias[int]</code> got <code>invalid-sequence-index</code>. Now skipped inside annotations when evaluation is postponed. Diff read 8 December: no CI or config files, no risky calls, ASCII only. Runs held. Runs approved 10 December. CI 10 December: tests green, primer no effect, <code>pre-commit.ci</code> red (formatting or lint in the diff).',
        'Wait for the author to fix pre-commit (FP, 4.3.0).',
    ),
    11928: (
        "approve",
        "held",
        "decision",
        "New (7 December), 62 lines by FullStraing for issue 11304 (labelled Needs decision, no other PR): no <code>consider-using-enumerate</code> when the indexed element is only the target of an augmented assignment (<code>values[i] *= factor</code>), since enumerate would not avoid the index. Also exempts chained targets (<code>values[i][0] *= 2</code>), where <code>for v in values: v[0] *= 2</code> works, so that half is arguably a new false negative. The issue still needs your decision first. Diff read 7 December: no CI or config files, no risky calls, ASCII only. Runs held.",
        "Decide issue 11304 (I lean yes for <code>values[i] op= x</code>, no for the chained case), then approve the run (4.3.0).",
    ),
    11931: (
        "review",
        "green",
        "confirmed",
        "New (7 December), 58 lines by gracexnn for issue 9207 (Bug, FP, Import system, no other PR): a project file named <code>signal.py</code> or <code>http.py</code> got <code>unused-import enum</code> because astroid's module extenders inject imports into its locals. Imports not in the module body are now matched against the real imports of the file (walks the module once per such name). Test in <code>test_pylinter.py</code>, since it needs the file name. Related: astroid 3520 adds a <code>socket</code> extender, which would cause the same false positive for a local <code>socket.py</code>. Diff read 7 December: no CI or config files, no risky calls, ASCII only. Runs approved 8 December: green, primer no effect.",
        "Review (FP, 4.3.0).",
    ),
    11930: (
        "review",
        "green",
        "confirmed",
        "New (7 December), 35 lines by gracexnn for issue 10761 (FP, Lib specific, no other PR): <code>is_terminating_func</code> returned True if any inferred target was annotated <code>NoReturn</code>; now every inferred target must be (pyglet's GL loader returns either the native function or a <code>NoReturn</code> fallback). Side effect: an Uninferable among the targets now disables <code>unreachable</code> there (fewer messages). Reproduced with pyglet by the author. Diff read 7 December: no CI or config files, no risky calls, ASCII only. Runs approved 8 December: green. Primer: 9 <code>unreachable</code> removed (astropy darkenergy.py, psycopg pq_ctypes.py: ctypes-loaded functions), none added.",
        "Review the 9 removals (FP fix, 4.3.0: it changes when unreachable fires).",
    ),
    11923: (
        "review",
        "green",
        "feature",
        "New (6 December), 94 lines by hereiszepedro (author of astroid 3515) for issue 8263 (Enhancement, Needs PR, no other PR): new <code>asyncio-dangling-task</code> (W1521) in the stdlib checker when the result of <code>asyncio.create_task</code>/<code>ensure_future</code> is not stored (the event loop keeps only weak references, so the task can be garbage-collected mid-run). Includes message docs. Diff read 6 December: no CI or config files, no risky calls, ASCII only. Runs approved 6 December: green (CodSpeed is noise); primer: no effect, so no false positive on the 40+ projects, but also no true positive. New check: 4.3.0.",
        "Review (new check, 4.3.0).",
    ),
    11918: (
        "author",
        "changes",
        "confirmed",
        "New (5 December), 250 lines by Asimmirzac for issue 8658 (no other PR): <code>possibly-used-before-assignment</code> for a name defined only by a walrus in a non-leading operand of <code>or</code>/<code>and</code>, which short-circuit can skip. New messages on existing code: wants a primer look. Same author as astroid 3512. Diff read 5 December: no CI or config files, no risky calls, ASCII only. Runs approved 5 December: green (CodSpeed noise). Primer +3 <code>possibly-used-before-assignment</code> on home-assistant (<code>group</code>, <code>new_uid_base</code>, <code>new_unique_id</code>): check they are real. 6 December you requested changes: the 3 home-assistant primer hits are false positives; you pushed a2484c028 with functional tests that show them.",
        "Wait for the author to make your new tests pass (4.3.0).",
    ),
    11917: (
        "author",
        "red",
        "confirmed",
        "New (5 December), 118/-13 lines by subha5554t for the <code>invalid-name</code> half of issue 8986 (Help wanted, no other PR): <code>visit_functiondef</code> returned early for any method overriding a base method, which also skipped the argument-name checks. Now only the method name is exempt. New messages on existing code: wants a primer look. Diff read 5 December: no CI or config files, no risky calls, ASCII only. Runs approved 5 December: the <code>pylint</code> self-lint job is red. Primer: +25 <code>invalid-name</code> on overriding methods' arguments (astropy 11, music21 12, home-assistant 2; e.g. <code>ID</code>, <code>DBMS</code>), names often forced by the base signature.",
        "Wait for the author (self-lint). Then decide whether arguments forced by the overridden signature should be exempt (4.3.0).",
    ),
    11915: (
        "review",
        "green",
        "confirmed",
        "New (4 December), 130 lines by amritkang165 for issue 3506 (labelled Enhancement, Needs PR): <code>used-before-assignment</code> now reports comprehension conditions or iterables that read a target bound by a later <code>for</code> clause (<code>[x for x in data if y for y in data]</code>). New messages on existing code: wants a primer look. Diff read 4 December: no CI or config files, no risky calls, ASCII only. Runs approved 4 December: green, primer no effect (no new messages on the primer projects).",
        "Review (4.3.0: new messages).",
    ),
    11896: (
        "approve",
        "held",
        "confirmed",
        "New, 185 lines by Boulea7 for issue 6478 (FN): <code>differing-type-doc</code> now also reports a Sphinx parameter documented as one built-in type and annotated as another (<code>str</code> vs <code>int</code>). Only plain built-in names resolved in the annotation's scope, so user classes and generics are never compared. Opt-in extension. Diff read 1 December: no CI or config files, no risky calls, ASCII only. Runs held.",
        "Approve the run, then review.",
    ),
    11856: (
        "approve",
        "held",
        "confirmed",
        "New, 15 lines by wozhenbang2004: <code>global-variable-not-assigned</code> details explain that mutating a global does not need <code>global</code>. Docs only. Runs held.",
        "Approve the run, then merge: docs.",
    ),
    11865: (
        "approve",
        "held",
        "confirmed",
        "New, 23 lines by Taylor15200: docs on exempting framework subclasses from R0903, plus an option help tweak in <code>design_analysis.py</code>. Runs held.",
        "Approve the run, then review: docs.",
    ),
    11864: (
        "approve",
        "held",
        "confirmed",
        "New, 79 lines by Taylor15200 for issue 4772 (enhancement, High effort): no <code>raising-bad-type</code> when raising the result of a function that always raises. Runs held.",
        "Approve the run, then review.",
    ),
    11862: (
        "approve",
        "held",
        "confirmed",
        "New, 492 lines by Y2XNishan for issue 4033 (FN): constructor arguments not checked for <code>raise MyError</code> (implicit instantiation). Large for a FN. Runs held.",
        "Approve the run when time allows; big review.",
    ),
    11882: (
        "approve",
        "held",
        "confirmed",
        "New, 87 lines by NakulKhanna2001 for issue 8879 (FN): <code>invalid-name</code> not reported on repeated instance attribute assignments. Runs held.",
        "Approve the run, then review: check the primer for new invalid-name hits.",
    ),
    11861: (
        "approve",
        "held",
        "confirmed",
        "New, 23 lines by Y2XNishan for issue 6568 (invalid-name FP/FN): PascalCase class attribute naming style rejects underscore prefixes. Runs held.",
        "Approve the run, then review.",
    ),
    11876: (
        "approve",
        "held",
        "confirmed",
        "New, 48 lines by APX403 for issue 8686 (FP, Control flow): <code>used-before-assignment</code> for an assignment in an inner <code>try</code>/<code>finally</code> nested in an <code>except</code> handler. Runs held.",
        "Approve the run, then review.",
    ),
    11879: (
        "approve",
        "held",
        "confirmed",
        "New, 50 lines by shashank11yadav (issue author) for 11878 (FP): <code>unexpected-special-method-signature</code> miscounts when <code>self</code> is positional-only (<code>def __exit__(self, /, exc_type, value, tb)</code>). Runs held.",
        "Approve the run, then review.",
    ),
    11888: (
        "approve",
        "held",
        "confirmed",
        "New, 140 lines by StrikeRougeAgent for issue 8443 (enhancement, 3 reactions): new <code>cache-dir</code> option to set where persistent data (stats cache) is stored, instead of only <code>PYLINT_HOME</code>. Touches <code>caching.py</code>, right after the GHSA-r376 symlink fix there: check it keeps the symlink refusal and the 0700 mode. Diff read 29 November: no CI or config files, no risky calls, ASCII only. 3 December: merged main (10 commits, conflicts with the GHSA-r376 fix in caching.py resolved) and added a commit: the crash report directory is created with mode 0700 under <code>cache-dir</code>. New <code>get_pylint_home(cache_dir)</code> in constants.py; the symlink refusal stays in <code>save_results</code>. Diff re-read 3 December: no CI or config files, no risky calls, ASCII only. Runs held. Enhancement: 4.3.0.",
        "Approve the run, then review against the 4.1.5 security fix in caching.py (4.3.0).",
    ),
    11824: (
        "review",
        "green",
        "confirmed",
        "New (14 November), 160 lines by Dio77799 for issue 8501 (false positive): <code>import pkg.sub</code> reported unused when the submodule is only reached through another binding of the package (<code>import pkg as alias; alias.sub</code>, <code>from pkg import mid</code>). Before reporting a dotted import, walks every <code>Name</code> in the scope (the module for top-level imports), follows its attribute chain and checks whether a binding of that name is an import of a parent package. Diff read 14 November: only variables.py and tests, no risky calls, ASCII only. Watch: <code>scope.nodes_of_class(nodes.Name)</code> per unused dotted import is a full-module walk with a <code>lookup</code> per matching name, so cost grows with module size times unused dotted imports; check the benchmark/primer timing. 15 November CI at ab8b9a957: green. Primer removes astropy <code>Unused import pyarrow.csv</code> (the fix, true) and an astropy <code>no-member</code> on <code>ndarray.mask</code> that the change cannot touch (noise); pandas L505 noise. 28 November: the author pinged (fixes a CPython <code>concurrent/futures/process.py</code> case).",
        "Review: check the cost of the module walk per dotted import (benchmark job), otherwise small and correct on the primer.",
    ),
    11814: (
        "author",
        "changes",
        "confirmed",
        "New (13 November), 170 lines by moelomda (first PR) for issue 8305 (bug): a relative <code>spelling-private-dict-file</code> in a config file followed the working directory, so running from a subdirectory missed the dictionary or created an empty one there. Now <code>_config_initialization</code> resolves it against the config file's directory before CLI options apply; CLI paths stay relative to the working directory. 151-line test file (ini/toml, <code>~</code>, <code>$VAR</code>, empty, CLI override, real Enchant). Diff read 13 November: no CI or config files, no risky calls; tests only set <code>HOME</code>/env in <code>monkeypatch</code>. Design question: special-cases one option; other path options (<code>ignore-paths</code>, <code>source-roots</code>...) have the same cwd problem, and it changes behaviour for configs that relied on the cwd. 14 November: still held (the pasted loops broke on line wrapping), head unchanged. 15 November CI at 943a55857: green; primer only known noise. 3 December you requested changes: generated configs would store an absolute path; resolve it when the spelling checker reads it instead.",
        "Wait for the author.",
    ),
    11813: (
        "review",
        "green",
        "confirmed",
        "New (13 November), 251 lines by raghupathi321 (first PR) for issue 5083 (false negative from 2021; earlier PR #5137 closed stale, the 2022 claim expired): <code>useless-parent-delegation</code> now also reports <code>Parent.method(self, ...)</code> when it only forwards to the parent by name. Guards: the first argument must be the method's own receiver, the named parent must be the class the MRO would pick anyway (so a call that deliberately skips an override stays quiet), and bases must be known. Existing tests gain 7 new expected messages (<code>AAAA.__init__(self)</code>-style overrides). Side change: <code>_signature_from_arguments</code> now drops the first argument by position instead of by the name <code>self</code>. Diff read 13 November: no CI or config files, no risky calls, ASCII only. Expect many primer hits: the explicit-parent style is common in older code. 14 November: still held (the pasted loops broke on line wrapping), head unchanged. 15 November CI at a9e18cca9: green. Primer adds 5 <code>useless-parent-delegation</code>: astropy one <code>__init__</code>, pandas <code>cummin</code>/<code>cummax</code>/<code>cumsum</code>/<code>cumprod</code> (explicit <code>NDFrame.cumX(self, ...)</code> overrides; check whether they exist only to carry a <code>@doc</code> decorator or docstring, which would make them false positives). Rest is known noise (astropy ancestors count, django settings names).",
        "Review: open the four pandas hits first; if the overrides only add a docstring/decorator, ask for that guard (the super() form already skips documented overrides?).",
    ),
    11806: (
        "review",
        "pending",
        "confirmed",
        "New, 77 lines by marksmayo (performance): three caches: <code>get_module_part</code> in the imports checker (reset in <code>open()</code>; this is the cache that never landed in the cyclic-import perf work, about -25% on ansible then), a per-scope <code>frozenset</code> of assigned names for <code>used-before-assignment</code> (<code>lru_cache</code>, cleared with the others), and callbacks per node class in <code>ASTWalker.walk</code>. 1.5-2.5% on astroid; the imports cache should matter more on big import graphs. Caches are where behaviour hides: check the reset points. Not run locally. 10 November CI: only the self-lint job is red, spelling hook on <code>pylint/utils/ast_walker.py</code> comment word <code>lowercased</code>; primer only the pandas L505 noise. 10 November evening: the author pushed <code>0426ce904</code>, which only rewords the comment (diff read 12 November); the new runs are held. 12 November CI: all green, primer no effect. 16 November: Pierre has an unsubmitted (PENDING) review on it. 19 November: rebased and force-pushed (c78fa81e0), speedup estimate dropped from the fragment. Primer no effect; CodSpeed red only on walltime cold_start -4.5% (noise).",
        "Submit your pending review (or redo it on the rebased head).",
    ),
    11805: (
        "review",
        "green",
        "feature",
        "New, 40 lines by marksmayo (no issue, maintenance): <code>nodes_of_class(nodes.Break, nodes.Continue)</code> in <code>_inferred_to_define_name_raise_or_return_for_if_node</code> passes <code>Continue</code> as <code>skip_klass</code>, so only <code>break</code> was ever permissive. The PR keeps that behaviour on purpose (making <code>continue</code> permissive would hide real <code>possibly-used-before-assignment</code>), writes <code>nodes_of_class(nodes.Break)</code> with a comment, and adds tests pinning it. No output change. 10 November CI: everything green except the changelog check, which ran before the <code>Skip news</code> label was added; rerun that one job. 12 November: the rerun failed again because a rerun replays the original <code>opened</code> event, whose label list had no <code>Skip news</code>; the <code>labeled</code> run already skipped the job. The red check is stale, not a real failure. 19 November: rebased and force-pushed; now fully green (changelog check passes), primer no effect.",
        "Quick review and merge.",
    ),
    11800: (
        "review",
        "green*",
        "confirmed",
        "New, 60 lines by chrikrah (active reviewer here) as a follow-up to your unreleased b58ab46 (async dunders in <code>bad-dunder-name</code>): adds six dunders that fail when <code>async</code> (<code>__getstate__</code>, <code>__reduce_ex__</code>, <code>__getnewargs__</code> ...) to <code>ASYNC_INCOMPATIBLE_DUNDER_METHODS</code> and removes <code>__reversed__</code>, which <code>reversed()</code> returns unchanged. Each claim backed by a runtime probe on 3.12/3.13. Unreleased code, so no changelog needed. 10 November CI: everything green except the changelog check, which ran before the <code>Skip news</code> label was added; rerun that one job. 12 November: the rerun failed again because a rerun replays the original <code>opened</code> event, whose label list had no <code>Skip news</code>; the <code>labeled</code> run already skipped the job. The red check is stale, not a real failure.",
        "Review (your own code, quick); ignore the stale changelog check.",
    ),
    11796: (
        "approve",
        "held",
        "confirmed",
        "New, 56 lines by yxshee for issue 8250 (FP, Minor): docparams reports <code>missing-return-doc</code> / <code>missing-return-type-doc</code> (and the yield pair) once per <code>return</code>, all on the <code>def</code> line; now once per function. #11792 for the same issue was closed by its author on 8 November. Not run locally.",
        "Approve the run; review.",
    ),
    11794: (
        "approve",
        "held",
        "confirmed",
        "New, 65 lines by lyn1dev for issue 5361 (FN, enhancement): <code>superfluous-parens</code> missed <code>for ((x)) in items:</code>; now checks the outer pair, still allows tuples and precedence parens. Says AI wrote it. 0 reactions. Not run locally.",
        "Leave held; approve when the queue is short.",
    ),
    11801: (
        "author",
        "fixes",
        "feature",
        "New, 107 lines by zheng-guannan577 for issue 9507 (docs, Needs PR): how to set <code>sys.path</code> / <code>PYTHONPATH</code> so pylint lints the checkout, not an installed copy (editable install, <code>init-hook</code>, pipx/pre-commit caveats). Doc build checked by the author. 13 November read: references all resolve, but (1) it says pylint imports the code it analyses, which is wrong (astroid parses it); (2) it pushes <code>init-hook</code> hard, including a venv <code>site-packages</code> glob one-liner, which runs code from the config file and goes against the config-trust work; (3) it links open PR #9721 from the user guide, which will go stale.",
        "Ask for the three fixes (no import, prefer <code>source-roots</code>/<code>PYTHONPATH</code> over <code>init-hook</code>, drop the #9721 link); then merge.",
    ),
    11789: (
        "review",
        "green",
        "confirmed",
        "New, 485 lines by Julfried (19 merged pyreverse PRs since 2024) for issue 7686 (bug, <em>Needs PR</em>): pyreverse drops inheritance links in a flat folder with bare imports. Stacked on Julfried's #11664 (directory-based pyreverse tests) and carries its commits until that merges; the fix itself is in <code>diadefslib.py</code> / <code>diagrams.py</code>. Green. The 2024 test-only PR #9693 shows the same case.",
        "Review #11664 first, then this after its rebase (with DudeNr33).",
    ),
    11784: (
        "decide",
        "design",
        "feature",
        "New, 43 lines by inchang-ing for issue 11783 (filed 5 November, <em>Needs triage</em>): <code>def f(): pass</code> gives <code>too-many-statements (2/1)</code>. By design the counter starts at 1 for the <code>def</code> itself, so every function is one over its body. The PR only special-cases a body that is a sole <code>pass</code> (seed 0), so <code>def f(): pass</code> counts 1 but <code>def f(): return 1</code> still counts 2: inconsistent. Green. 10 November: saruk-vedant reviewed (sole <code>...</code> is the same placeholder as <code>pass</code>); inchang-ing addressed it in <code>0fc0729</code>, green, primer no effect.",
        "Decide: close the issue as working as intended (the def counts, document it), or stop counting the def everywhere (shifts every count by one, primer + changelog). Either way the sole-pass special case should not land.",
    ),
    11776: (
        "decide",
        "design",
        "feature",
        "New, 36 lines by Sachit23 (first PR) for issue 9923 (Enhancement + Documentation): <code>nested-min-max</code> suggests <code>min(lo, hi, elements)</code> for <code>min(lo, hi, min(elements))</code>, which compares a list with ints. Suppresses the message when the inner call has one argument that cannot be safely splatted. You wrote on the issue (October 2025) that it needs a better suggestion such as <code>min(lo, hi, *elements)</code>; zackw answered that splatting a huge generator is bad. This PR takes the suppress route, and turns <code>max(3, max(max(MATRIX)))</code> silent. Marked ready for review on 8 November.",
        "Decide: suppress (this PR) or suggest the splat for known-small iterables; then review.",
    ),
    11779: (
        "review",
        "green",
        "confirmed",
        'New, 37 lines by Parsiffall1 for issue 9239 (FP): <code>too-many-function-args</code> on <code>self.handlers["handle"](self, 1)</code>, a function taken from a class-level dict and called with explicit <code>self</code>. A bare <code>FunctionDef</code> is never bound, so <code>_determine_callable</code> now counts no implicit <code>self</code>; that replaces the old special case for calls inside the class body (removed). The whole functional suite will tell whether the removal is safe. Not run locally. 8 November: 46 green, full suite passes with the old special case removed, primer no effect.',
        "Review.",
    ),
    11773: (
        "review",
        "green",
        "confirmed",
        "New, 195 lines by Thanatos9404 (first PR) for issue 7790 (FN, Needs PR): <code>self.x = 1</code> in <code>__init__</code> of a <code>@dataclass(slots=True)</code> class raises <code>AttributeError</code> at runtime and pylint says nothing. Emits <code>assigning-non-slot</code>, taking the fields (minus <code>ClassVar</code>) as slots and giving up when an ancestor has no slots. Only <code>dataclass(...)</code> by name, so <code>pydantic.dataclasses</code> and similar stay silent. Not run locally. 8 November: 48 green, primer only the pandas position noise.",
        "Review.",
    ),
    11771: (
        "review",
        "ready",
        "confirmed",
        "New, 15 lines by udsy19 (no issue, FP): <code>nested-min-max</code> suggests <code>max(0, -5, 1, key=abs)</code> for <code>max(0, max(-5, 1), key=abs)</code>, which returns -5 instead of 1: the outer <code>key=</code> would also apply to the lifted arguments. Skips any outer keyword (covers <code>**kwargs</code>; <code>default=</code> is already a TypeError with several positionals). Reverses the guard line #11131 added on purpose, rightly. Green.",
        "Review and merge (small, provably correct).",
    ),
    11770: (
        "review",
        "green",
        "confirmed",
        "69 → 150 lines by inchang-ing for issue 11769 (FP, filed by cdce8p): <code>used-before-assignment</code> on <code>str(var) if (var := 2) else None</code> nested in a dict value inside another dict. The 5 November rewrite answers the coverage and shape worries: <code>_value_may_use_and_assign()</code> now only accepts an <code>IfExp</code> whose test is a walrus on the same name in the same scope, reached through literal containers only (no lambda, call or short-circuit). Seven new negative tests (unrelated conditional, other name, lambda, <code>or</code>, read in the test, conditional binding). CI green incl. codecov, primer no effect.",
        "Review: the rule is now narrow and well-tested; merge if the helper reads clearly enough.",
    ),
    11768: (
        "decide",
        "dup",
        "duplicate",
        'Trusted (Redoubts, first merged PR 2021). 126 lines for their issue 11767 (FP): <code>invalid-name</code> on <code>record.FieldName = ...</code> in <code>consumer.py</code> when <code>model.py</code> is in the same <code>-j1</code> run, inline <code>disable</code> ignored. Green, codecov 100%, primer removes real cross-module names (django <code>SQL_KEYWORD</code>, astropy <code>standardID</code>, music21 <code>ps</code>). Same fix as #11691 (b84330808, issue 9666, opened earlier, run still held): both keep only <code>instance_attrs</code> nodes whose <code>root()</code> is the class\'s module; #11691 also covers <code>non-ascii-name</code>. Issue 11767 = 9666. chrikrah approved on 5 November after checking the new tests fail on the base checker. 10 November: Redoubts pushed <code>210f99ec9</code> ("chrikrah rc"), only a changelog sentence saying names assigned outside the defining module are no longer checked; runs held. Runs approved 12 November. 12 November CI at 210f99ec9: green; primer adds two astropy <code>too-many-ancestors</code> count changes (23 to 22, 28 to 27) that this naming change cannot cause (astropy file-order noise) plus the expected removed cross-module names.',
        "Pick one: merge this (trusted, green) and ask it to add non-ascii-name, crediting #11691; or approve #11691's run and close this. Close 11767 as a duplicate of 9666 either way. The new commit's runs are held (changelog-only change, read).",
    ),
    11736: (
        "decide",
        "dup",
        "duplicate",
        "49 lines by summeriver13 for issue 11734 (FP): <code>undefined-variable</code> on <code>def clone(self) -&gt; Local</code> in a class local to a function, with deferred annotations. Back after the account deletion. Same bug as 8145: #11694 (agustin18, green, in your review) fixes it in the guard this PR names as the root cause, and passes this PR's whole test file. #11759 is a third copy.",
        "Merge #11694, then close this and #11759 as duplicates.",
    ),
    11667: (
        "review",
        "ready",
        "confirmed",
        "New, 142 lines by summeriver13 for issue 7470 (FP, 1 reaction, re-confirmed by a user on 14 October): <code>function-redefined</code> for a function defined in two <code>case</code> branches of one <code>match</code>. Run released 22 October: green, primer clean.",
        "Review.",
    ),
    11666: (
        "review",
        "green",
        "confirmed",
        "54 lines by summeriver13 for issue 10827 (FP): <code>unused-wildcard-import</code> for names the module's <code>__all__</code> excludes, and <code>from . import *</code> reported as an unused <code>*</code>. The account is back (30 October), so this PR is open again, now beside #11753 (20 lines, same issue, opened while this one 404ed). This one came first and also covers <code>from . import *</code>. 8 November: 48 green, primer only astropy noise. 9 November: the author pinged for a review.",
        "Review; check chrikrah's case from #11753 (unused <code>import os</code> after <code>from os.path import *</code> still reported).",
    ),
    11759: (
        "decide",
        "dup",
        "duplicate",
        "New, 56 lines by ansh-rohilla for issues 8145 and 11734: <code>undefined-variable</code> on a "
        "self-referencing annotation in a class nested in a function, with postponed annotations. Third PR "
        "for this bug: #11694 (agustin18, green, you are reviewing it) already fixes it in the same "
        "<code>_check_consumer</code> guard.",
        "Close as a duplicate of #11694.",
    ),
    11760: (
        "author",
        "question",
        "feature",
        "New, 413 lines by HoBoIs: a checker for decompression bombs (<code>zipfile</code> <code>extract</code>/<code>extractall</code> without size checks). 12 jobs red. You requested changes on 29 October: the home-assistant primer hit is a false positive, and telling every possible size check apart is hopeless. The author answers that the zipfile docs warn against <code>extractall</code> and offers another heuristic. 2 December: HoBoIs asked you whether a narrower implementation (far fewer false positives, fewer cases found) would be preferable. 2 December you answered: the idea is hard to maintain in pylint, better as a pylint extension in its own pip package.",
        "Wait for HoBoIs; close if they agree to publish it as a separate plugin.",
    ),
    11761: (
        "approve",
        "held",
        "confirmed",
        "New, 15 lines by chrikrah, no issue (FN): <code>deprecated-method</code> for "
        "<code>PurePath.as_uri()</code>, deprecated in Python 3.14 (removal in 3.19). Added to the 3.14 "
        "set of <code>DEPRECATED_METHODS</code>; <code>Path(...).as_uri()</code> stays quiet and is "
        "pinned in the test.",
        "Approve the run; quick review.",
    ),
    11751: (
        "author",
        "red",
        "confirmed",
        '50 lines by chrikrah, no issue (FN): <code>bad-open-mode</code> accepts <code>open(path, "rU")</code>, '
        "which raises <code>ValueError</code> since Python 3.11; <code>U</code> now allowed only when "
        "<code>py-version</code> is below 3.11. Only the documentation job is red: the message help changed, "
        "so <code>doc/user_guide/checkers/features.rst</code> needs regenerating (<code>tox -e docs</code>). "
        "Primer: only the django/astropy/music21 baseline drift shared with #11752.",
        "Wait for the regenerated features.rst, then review.",
    ),
    11752: (
        "review",
        "ready",
        "confirmed",
        "New, 80 lines by udsy19, no issue (FP): <code>consider-using-sys-exit</code> on <code>exit()</code> "
        "in a nested function when an enclosing function did <code>from sys import exit</code>; and an "
        "imported <code>exit</code> hid calls to the builtin <code>quit</code>. Replaces "
        "<code>_has_exit_in_scope</code> (current scope + module only) with <code>func.lookup(name)</code> "
        "and reports only when it resolves to builtins. CI green; primer only baseline drift. Not run locally.",
        "Review (small, clean use of lookup).",
    ),
    11748: (
        "approve",
        "held",
        "confirmed",
        "New, 38 lines by InnoxCodes for issue 9223 (FP, <em>Needs investigation</em>): "
        "<code>unused-import</code> when the only use is in the string value of "
        '<code>Alias: TypeAlias = "Foo | None"</code>. Adds '
        "<code>is_node_in_explicit_type_alias_value</code> next to the annotation-context check. Not run "
        "locally.",
        "Approve the run, then review.",
    ),
    11749: (
        "approve",
        "held",
        "confirmed",
        "New, 29 lines by InnoxCodes for issue 9689 (FP): <code>used-before-assignment</code> when the "
        "<code>nonlocal</code> declaration sits inside a <code>try</code>/<code>while</code> block, because "
        "only <code>frame.body</code> was scanned. Now <code>nodes_of_class(nodes.Nonlocal)</code> skipping "
        "nested functions, lambdas and classes. Not run locally.",
        "Approve the run, then review.",
    ),
    11743: (
        "author",
        "question",
        "feature",
        "New, 188 lines by fly1d for issue 5092 (<em>Documentation</em>, 1 reaction): with no Enchant dictionary installed, <code>--spelling-dict=en_US</code> fails with an empty list of valid choices; now says no dictionaries are available and to check pyenchant. Adds a custom <code>_SpellingDictionaryAction</code> and widens <code>_Argument.action</code> typing to <code>type[argparse.Action]</code>. CI green, primer no effect. A lot of machinery for one error message. 30 November: DanielNoord asked whether it can call <code>super()</code>.",
        "Wait for the author.",
    ),
    11740: (
        "approve",
        "held",
        "confirmed",
        "New, 151 lines by Enesuygurs for issue 157 (FN, 0 reactions, Needs PR): a name bound by "
        "<code>except E as exc:</code> is deleted when the handler ends, but once <code>exc</code> was "
        "used (before the <code>try</code> or inside the handler) a later <code>if exc is not None:</code> "
        "is not reported. New <code>_check_name_deleted_by_except_handler</code> in the already-consumed "
        "branch: same block after the <code>try</code>, no rebinding after the handler, handler not ending "
        "in raise/return/break/continue; <code>possibly-used-before-assignment</code> if bound before the "
        "<code>try</code>, else <code>used-before-assignment</code>. Test fails on main, passes with the PR. "
        "Line-number based (<code>tolineno &lt; lineno</code>), so the primer is what tells whether it "
        "adds false positives.",
        "Approve the run; review once the primer is in.",
    ),
    11737: (
        "approve",
        "held",
        "feature",
        "New, 65 lines by kurupashwin482-web for issue 11718 (enhancement, Needs PR): "
        "<code>broad-exception-caught</code> on <code>with contextlib.suppress(Exception):</code>. New "
        "<code>visit_with</code>; test fails on main, passes with the PR. Gaps: no <code>async with</code> "
        "counterpart (the rule your #11722 enforces), no <code>only_required_for_messages</code>, and the "
        "fragment is typed <code>new_check</code> for an extension of an existing message.",
        "Low priority; when you get to it, ask for the async visitor and a feature/false_negative fragment.",
    ),
    11733: (
        "approve",
        "held",
        "confirmed",
        "New, 47 lines by LindseyZ1205, no issue (FP in the unreleased <code>looping-through-iterator</code>, "
        "your #10570): a parameter named like a module-level iterator (<code>def f(rows): for ... for row in "
        "rows</code>) was taken for that iterator. Seeds the function scope with <code>argnames()</code> as "
        "safe; rebinding a parameter to an iterator still reports. New test fails on main, passes with the PR.",
        "Approve the run and review before 4.2.0 ships the checker.",
    ),
    11731: (
        "approve",
        "held",
        "confirmed",
        "New, 240 lines by hector2394 for issue 10055 (FP, 0 reactions): <code>cell-var-from-loop</code> on "
        "a generator of lambdas consumed by one <code>for</code> loop that calls each lambda at once. Narrow "
        "escape rules (single binding and use, no deferred read). Tests fail on main, pass with the PR. Third "
        "open <code>cell-var-from-loop</code> PR in <code>variables.py</code> with #11725 and #11727. The author pinged you on 7 November.",
        "Hold; review after #11725 and #11727, the three touch the same function.",
    ),
    11728: (
        "review",
        "ready",
        "confirmed",
        "New, 60 lines by dchaudhari7177 for issue 9517 (FN): <code>missing-timeout</code> ignored "
        "<code>requests.Session().get(...)</code>. Only adds the eight "
        "<code>requests.sessions.Session</code> methods to the <code>timeout-methods</code> default, "
        "as the review of the stale #9526 suggested; no checker logic. Green; new test fails on main.",
        "Review (mirrors in examples/ and all-options.rst included) and merge.",
    ),
    11727: (
        "author",
        "changes",
        "confirmed",
        "New, 89 lines by VamikaSinghal for issue 5508 (FP, 1 reaction): <code>cell-var-from-loop</code> "
        "on <code>sorted(xs, key=lambda x: d[k])</code> inside a loop. Exempts a lambda passed to "
        "<code>sorted</code>/<code>min</code>/<code>max</code>/<code>list.sort</code>. Test fails on main, "
        "passes with the PR. chrikrah blocked on 25 October: <code>min</code>/<code>max</code> return the "
        "lambda itself (positionally too, not only via <code>default=</code>), so it escapes the loop "
        "without W0640.",
        "Wait for the author.",
    ),
    11725: (
        "approve",
        "held",
        "confirmed",
        "New, 250 lines by LJimmy007 for issue 8221 (FN, 0 reactions): <code>cell-var-from-loop</code> "
        "skipped generator expressions saved in a loop and consumed later. Separates a genexp's lazy "
        "body from its eager first iterable.",
        "Approve with the next batch.",
    ),
    11723: (
        "review",
        "green",
        "confirmed",
        "New, 9 lines by Pushkar-Shahi for issue 11702 (docs): follow-up to the merged #11710, says in the <code>logging-format-style</code> help that stdlib <code>logging</code> only formats with <code>%</code>, so <code>new</code> is for third-party loggers. That is the gap the 22 October triage of 11702 named. 8 November: 46 green.",
        "Read the 9 lines and merge; closes 11702.",
    ),
    11714: (
        "approve",
        "held",
        "confirmed",
        'New, 23 lines by nk-batman21 for their issue 11713 (FP, reproduced on 4.1.3): <code>bad-string-format-type</code> on <code>"%-*s %d" % (width, name, count)</code>: a <code>*</code> width takes its own argument, so every later argument was checked against the wrong type. Also catches the real mismatches it used to miss. On 25 October added the <code>"%*.*f"</code> case agustin18 asked for, which re-held the run. Primer only noise.',
        "Approve the run, then review.",
    ),
    11717: (
        "approve",
        "held",
        "feature",
        'New, 224 lines by anyingiit (AI-generated, "requested by winshyon") for issue 7534 '
        "(enhancement, Help wanted, 0 reactions): optional extension "
        "<code>non-standard-exit-argument-names</code> (C3801) for <code>__exit__</code> / "
        "<code>__aexit__</code> parameters not named <code>exc_type, exc_value, traceback</code>.",
        "Low priority.",
    ),
    11697: (
        "approve",
        "held",
        "confirmed",
        "New, 43 lines by mehdimirzafaruk for issue 8628 (FP): <code>missing-param-doc</code> on "
        "Sphinx <code>:param Union[str, int] name:</code>; the regex refused a space after a comma.",
        "Approve the run.",
    ),
    11708: (
        "approve",
        "held",
        "confirmed",
        "New, 152 lines by ykakade for issue 9745 (Proposal, 0 reactions): "
        "<code>invalid-overridden-method</code> accepts a sync override that directly returns a "
        "coroutine call (<code>return sleep(0)</code>) of an async parent, and the reverse. Return "
        "annotations alone do not count.",
        "Low priority: approve with the next batch.",
    ),
    11704: (
        "review",
        "ready",
        "confirmed",
        "53 lines by mehdimirzafaruk for issue 6856 (FN, 0 reactions): "
        '<code>repeated-keyword</code> skipped built-ins like <code>print(end="!", '
        '**{"end": "?"})</code>, because the check came after the early return for callees '
        "without argument information. Moves the check up; on 27 October also reports a key repeated "
        "inside one <code>**{...}</code> mapping. Run approved: CI green, primer no effect. chrikrah approved on 6 November after checking the tests fail on the base checker.",
        "Review (low priority).",
    ),
    11670: (
        "approve",
        "held",
        "confirmed",
        "New, 77 lines by abdull-ah-med for issue 2589 (FP): <code>redefined-outer-name</code> on a "
        "local <code>import xml.etree</code> when <code>import xml</code> is already at module "
        "level.",
        "Approve the run, then review.",
    ),
    11691: (
        "decide",
        "dup",
        "duplicate",
        "49 lines by b84330808 for issue 9666 (FP): <code>invalid-name</code> ignores a module-level disable when <code>self._srv_status.field = ...</code> is assigned on a ctypes <code>Structure</code> defined in another module. Same fix as #11768 (trusted, green, issue 11767 = this bug), opened first, and also filters <code>non-ascii-name</code>. Run never approved.",
        "Decide together with #11768 (see there).",
    ),
    11692: (
        "approve",
        "held",
        "confirmed",
        "New this morning, 101 lines by b84330808 for issue 9424 (FP): "
        "<code>arguments-differ</code> when an override fills in a <code>ParamSpec</code> "
        "(<code>*args: P.args, **kwargs: P.kwargs</code>) with concrete parameters, as mypy "
        "accepts.",
        "Approve the run, then review.",
    ),
    11673: (
        "review",
        "green",
        "confirmed",
        "59 lines by mehdimirzafaruk for issue 8680 (FN, 1 reaction): <code>missing-parentheses-for-call-in-test</code> missed methods, as in <code>if self.is_on:</code>. The author asked on 31 October whether the approach still fits; the run was never approved. 8 November: 46 green, primer only astropy noise.",
        "Review and answer the author's 31 October question.",
    ),
    11687: (
        "approve",
        "held",
        "confirmed",
        "New, 193 lines by ybai08 for issue 8968 (FN, 1 reaction, labelled Needs astroid update): "
        "<code>implicit-str-concat</code> missed f-strings and t-strings (<code>JoinedStr</code>, "
        "<code>TemplateStr</code>); done in pylint without the astroid change.",
        "Approve the run; decide whether the pylint-side fix is enough.",
    ),
    10953: (
        "approve",
        "held",
        "confirmed",
        "pytest-remaster for the functional suite, mchris86 branch you rebased on 17 October (10 "
        "commits); 10961 closed in its favour the same day. Run waits for approval.",
        "Approve the run; it unblocks the autofix branch stacked on it.",
    ),
    11657: (
        "review",
        "ready",
        "confirmed",
        "New, 26 lines by adityasinha-ghub for issue 11656 (FP): <code>useless-suppression</code> on disabled <code>deprecated-*</code> messages, because the exemption list still holds their pre-#6693 ids (W0402, W1505, W1511-W1513) instead of W4901-W4905. Run waits for approval. Run released 22 October: green; primer removes 20 astropy useless-suppression hits on deprecated-* disables, the intended fix.",
        "Review.",
    ),
    11659: (
        "approve",
        "held",
        "confirmed",
        "New, 70 lines by devanshranjan10 (FP+FN): <code>return-in-finally</code> flagged a "
        "<code>return</code> inside a function defined in the <code>finally</code> clause, and missed "
        "nested <code>finally</code> clauses. Same author and walk as #11621 (break/continue in "
        "finally). Run waits for approval.",
        "Approve the run; review together with #11621.",
    ),
    11655: (
        "review",
        "ready",
        "confirmed",
        "New, 44 lines by Cherith1222 for issue 9624 (FP, 1 reaction): <code>unsupported-binary-operation</code> on PEP 604 unions like <code>int | None</code> in <code>.pyi</code> stubs, which never run. Run released 22 October: green, primer only noise.",
        "Review.",
    ),
    11646: (
        "approve",
        "held",
        "confirmed",
        "Issue 5471 (enhancement, 1 reaction): new <code>misplaced-module-dunder</code> check for "
        "module dunders like <code>__all__</code> below imports (PEP 8). Grew to 201 lines on 11 "
        "October; the new run waits for approval.",
        "Approve the run; decide whether the check is wanted.",
    ),
    11631: (
        "approve",
        "held",
        "confirmed",
        "New, 49 lines by DariusHQ for issue 5363 (FP, 0 reactions, Minor): "
        "<code>subprocess-run-check</code> when <code>check</code> comes from <code>**kwargs</code> "
        "unpacking a dict that always defines it. Inference over every possible dict.",
        "Approve the run, then review.",
    ),
    11630: (
        "review",
        "ready",
        "confirmed",
        "New, 38 lines by DariusHQ for issue 7351 (FP, 1 reaction): <code>unnecessary-dunder-call</code> on <code>mock.call.method.__setitem__(1, 2)</code>, which describes an expected mock call. Walks the attribute/call chain looking for <code>unittest.mock._Call</code>. Run released 22 October: green, primer clean.",
        "Review.",
    ),
    11629: (
        "approve",
        "held",
        "confirmed",
        "New, 56 lines by DariusHQ (one of 3 PRs opened within 8 minutes) for issue 7548 (FP, 0 "
        "reactions): <code>unused-import</code> on names used only in the string type argument of "
        '<code>typing.cast("set[Path]", x)</code>. Treats the first argument (or <code>typ=</code>) '
        "of <code>cast</code> as an annotation.",
        "Approve the run, then review.",
    ),
    11617: (
        "approve",
        "held",
        "confirmed",
        "New, 57 lines for issue 8577: <code>unnecessary-comprehension</code> suggests "
        "<code>list(a)</code> for <code>[(x, y) for x, y in a]</code>, which is only equivalent when "
        "the items of <code>a</code> already are tuples (for a list of lists it changes the result).",
        "Approve the run; false positive with a wrong suggestion.",
    ),
    11616: (
        "approve",
        "held",
        "confirmed",
        "New, 101 lines for issue 9517: <code>missing-timeout</code> only knew the module-level "
        "<code>requests.get()</code> and friends; it now also reports "
        "<code>requests.Session().get()</code> and the other session methods, which hang the same way "
        "without a timeout.",
        "Approve the run; false negative.",
    ),
    11614: (
        "approve",
        "held",
        "confirmed",
        "New, 36 lines, no linked issue: an <code>await</code> inside a generator expression makes it "
        "an async generator expression, which Python accepts outside an async function, so "
        "<code>await-outside-async</code> is a false positive there.",
        "Approve the run.",
    ),
    11430: (
        "approve",
        "held",
        "feature",
        "57 lines teaching <code>abstract-class-instantiated</code> about attrs fields; the issue was "
        "classed as library-specific. On 25 October the author added the aliased <code>@a.define</code> + "
        "<code>a.field()</code> and classic <code>@attr.s</code> + <code>attr.ib()</code> cases agustin18 "
        "asked for; the run waits for approval.",
        "Decide whether attrs support belongs in core, then approve the run.",
    ),
    11525: (
        "approve",
        "held",
        "feature",
        "364 lines for issue 8900, an issue never specified: an <code>isinstance</code> guard narrows a "
        "variant so <code>attribute-defined-outside-init</code> stays quiet.",
        "Approve the run, but read the narrowing rules before the tests; big for a false positive.",
    ),
    11416: (
        "approve",
        "held",
        "confirmed",
        "51 lines, <code>no-member</code> on an annotated enum value. Second PR from this contributor this month.",
        "Approve the run.",
    ),
    # ---- retrigger --------------------------------------------------------
    11855: (
        "retrigger",
        "red",
        "confirmed",
        "New, 13 lines by wozhenbang2004: FAQ clarification on suppressing <code>unused-argument</code>. Only red check is the changelog check, from before the Skip news label.",
        "Re-run the changelog check, then merge: docs.",
    ),
    11581: (
        "retrigger",
        "rerun",
        "feature",
        "47 lines for issue 9818: report <code>from __future__ import annotations</code> as a syntax "
        "error below Python 3.7. 41 checks green; the primer failed on a GitHub artifact HTTP 503 "
        "(ServerBusy) before running, and fail-fast cancelled the other shards.",
        "Re-run the failed primer jobs, then review.",
    ),
    11377: (
        "decide",
        "dup",
        "duplicate",
        "15 lines by rzaman8677 for issue 11353 (FP, <code>reimported</code> on <code>from . import json</code> next to <code>import json</code>), CI never ran since 3 September. Skips the comparison for any relative import, so it would also hide a real reimport through a relative path. #11778 (2 November) resolves the absolute name instead. 24 November: 11778's author wants to close theirs in favour of this one.",
        "Decide together with 11778.",
    ),
    11376: (
        "retrigger",
        "mis-linked",
        "duplicate",
        "<b>Links an issue closed as completed in June 2024</b>, and the titles do not match: the PR is about "
        "<code>invalid-name</code> parameter kinds, the issue about <code>duplicate-argument-name</code>.",
        "Ask which behaviour is actually being fixed before spending CI on it.",
    ),
    11308: (
        "retrigger",
        "no ci",
        "confirmed",
        "31 lines, stdin line endings on Windows. Open since 19 August with no run and no comment.",
        "Retrigger, then review. Nobody has said a word to this contributor.",
    ),
    11233: (
        "retrigger",
        "no ci",
        "confirmed",
        "313 lines against a duplicate-code false positive. You reviewed it once in August; CI has never run.",
        "Retrigger before the next review round, otherwise you are reading untested code.",
    ),
    11190: (
        "retrigger",
        "no ci",
        "confirmed",
        "39 lines, <code>superfluous-parens</code> false negative. Author's last comment is a month old and "
        "unanswered.",
        "Retrigger and answer.",
    ),
    10904: (
        "retrigger",
        "no ci",
        "feature",
        "110 lines adding a <code>:pylint:</code> Sphinx role. <b>Overlaps your own doc-linking series</b> — same "
        "target, different mechanism.",
        "Decide which mechanism wins before reviewing. Yours is further along; say so on the PR either way.",
    ),
    10950: (
        "retrigger",
        "no ci",
        "confirmed",
        "61 lines protecting versioned functional-test output from <code>--update-functional-output</code>. Small "
        "and squarely a maintainer concern.",
        "Retrigger and review — this is test-harness hygiene you benefit from directly.",
    ),
    11421: (
        "retrigger",
        "no ci",
        "confirmed",
        "141 lines, <code>no-member</code> on a contextmanager's generator return type. No test workflow "
        "ever ran.",
        "Retrigger. Same author as the next row: one close/reopen each.",
    ),
    11422: (
        "retrigger",
        "no ci",
        "confirmed",
        "233 lines on the confirmed isinstance-narrowing false positive in chained <code>and</code>. No "
        "test workflow ever ran.",
        "Retrigger. The size needs a primer run before review.",
    ),
    # ---- author's move ----------------------------------------------------
    11881: (
        "author",
        "changes",
        "confirmed",
        "New, 99 lines by dualfroz for issue 8776 (enhancement, pyreverse): <code>--no-sort-members</code> keeps attribute and method order as in the source. Runs held. DudeNr33 19 December: questions the option name --no-sort-members, asks for a reassigned class attribute test.",
        "Wait for the author on DudeNr33's points.",
    ),
    11989: (
        "author",
        "red",
        "feature",
        "New (12 December), +144/-2 by Pratricia, for issue 11980 (new feature request, filed today, not triaged): <code>hash-without-eq</code> (W1642) in the optional <code>eq-without-hash</code> extension. Opened hours after the issue: the request is not agreed yet. Diff read 12 December: checker and tests only, no risky calls, ASCII only. Runs held (extension, docs included). Rewritten 13 December (+407): now also <code>dataclass-field-hash-mismatch</code>, two new messages. Split as Pierre requested 14 December (f963e3a6d): only dataclass-field-hash-mismatch (W1664) in the eq_without_hash extension; the other two checks moved to spec issue 12014. Read clean. Runs approved 14 December. Documentation job red 15 December: regenerate the checker doc for W1664.",
        "Wait for author (fix the documentation job).",
    ),
    12004: (
        "author",
        "red",
        "feature",
        "New check path-join-with-absolute-path (os.path.join / Path / with absolute right side) in stdlib checker. Closes 2972 (Needs PR, accepted). +292/-4, diff read clean; also touches pyreverse colorized test outputs. Runs approved 13 December night. Red: generated messages doc not committed (tox -e docs leaves a diff), readthedocs red.",
        "Wait for author (commit generated docs).",
    ),
    12003: (
        "author",
        "red",
        "feature",
        "New checker C2504 unnecessary-encoding-declaration (UTF-8 PEP 263 cookie) in UnicodeChecker. Closes 3106 (Needs PR, accepted). +271/-1, diff read clean. Runs approved 13 December night. Red: pylint self-lint spelling 'honoured' in pylint/checkers/unicode.py, documentation job red.",
        "Wait for author (spelling + regenerate docs).",
    ),
    11988: (
        'author',
        'red',
        'fp',
        'New (12 December), +26/-19 by LJimmy007 (re-opened as 11987 with a wrong body, closed): <code>unspecified-encoding</code> missed <code>Path.write_text()</code> when the text contains a lowercase <code>b</code> (mode check read the text as mode). pre-commit.ci red, other runs held. Touches the same function as 11978. Diff read: checker and tests only, ASCII only.',
        'Wait for the author to fix pre-commit, then approve the run (FN, 4.3.0).',
    ),
    11977: (
        'author',
        'red',
        'confirmed',
        'New (12 December), +190/-9 by mottopanikeiku, closes 7460 (FN): <code>undefined-variable</code> when a name is read after <code>del</code> (was silent, raises <code>UnboundLocalError</code> at runtime). CI ran: only the <code>pylint</code> self-lint job red. Primer no effect.',
        'Wait for the author to fix the pylint job, then review (FN, 4.3.0).',
    ),
    11976: (
        'author',
        'red',
        'confirmed',
        'New (11 December), +20/-3 by qianeric-backup, no issue: an invalid yes/no option value (<code>--reports=maybe</code>) printed a tuple with a stray <code>None</code> and the accepted values in a <code>PYTHONHASHSEED</code>-dependent order; now plain message, tuples instead of sets. Diff read 11 December: config and tests only, ASCII only. CI ran: all green except Changelog Entry Check (no fragment).',
        'Wait for the author to add a bugfix fragment, then review (bug, small).',
    ),
    11885: (
        "author",
        "changes",
        "confirmed",
        "New, 10 lines by itushw, takes over 11177 (closed): optional <code>pytest-random-order</code> for issue 9063. You requested changes 29 November: fix the isolation failures it finds before merging, run it several times. CI red (7).",
        "Wait for the author.",
    ),
    11715: (
        "review",
        "ready",
        "confirmed",
        "New, 127 lines by fly1d for issue 9160 (FP, 0 reactions): <code>import-private-name</code> on "
        "<code>from _sibling import Public</code> when <code>_sibling.py</code> sits next to the file. "
        "Spelling fixed 26 October, CI green. Tests fail on main (8), pass with the PR. Primer removes 3 "
        "pytest messages (<code>_SubTest</code>, <code>_subtest_msg_sentinel</code> imported from a sibling "
        "<code>_pytest</code> module).",
        "Review.",
    ),
    11641: (
        "author",
        "spelling",
        "confirmed",
        "Issue 10025 (FP): <code>import-self</code> when an extensionless script has the same basename as an importable module. New commit 1 November answers your changes requested: the unit test is now functional tests. The previous red was the spelling check on <code>extensionless</code>; the word is still in the diff, so check whether it moved out of the docstring. Primer only noise. 8 November: 42/43, only <code>pylint</code> red: spelling of <code>extensionless</code> in the new <code>test_functional</code> docstring.",
        "Ask for the spelling fix (or add the word to the custom dict on main).",
    ),
    11579: (
        "decide",
        "design",
        "feature",
        "Enhancement: flag calls in default arguments, extending "
        "<code>dangerous-default-value</code>. chrikrah confirmed the 16 October blockers fixed, but the "
        "fixed allow-list takes typer from 1 to 80 messages. On 26 October the author asked how to go on: "
        "bring back the <code>allowed-default-calls</code> option they removed, or make the check an "
        "optional extension. On 29 October they agreed to make the list configurable and asked "
        "whether that means a new command line option.",
        "Answer: yes, an option (e.g. <code>allowed-default-calls</code>) is how a list is made extensible.",
    ),
    11662: (
        "author",
        "astroid",
        "confirmed",
        "120 lines by Anandb71 for issue 9192 (FN): <code>modified-iterating-list</code> missed "
        "lists astroid cannot infer. After your 14 October review the author moved the fix to astroid "
        "#3452 (29 October, 382 lines: names unpacked from generators in <code>for</code> loops, plus an "
        "<code>os.walk()</code> brain); with it, pylint main reports #9192's snippet and Django's pre-fix "
        "<code>compilemessages.py</code> with no checker change. This PR then shrinks to a functional test.",
        "Approve and review astroid #3452 first.",
    ),
    11424: (
        "author",
        "astroid",
        "confirmed",
        "Issue 10091 (FP): <code>no-member</code> on <code>__value__</code> of a PEP 695 "
        "<code>type</code> alias. The author is writing the astroid change (alias name infers to a "
        "<code>typing.TypeAliasType</code> instance); you want to keep this PR for its regression "
        "tests.",
        "Wait for the astroid PR, then trim this one to tests.",
    ),
    11618: (
        "author",
        "waiting",
        "feature",
        "You requested changes on 10 October. Docs for issue 8196 (<code>too-many-locals</code> "
        "rationale).",
        "Waiting on the author.",
    ),
    11432: (
        "author",
        "waiting",
        "confirmed",
        "You requested changes on 4 October (much shorter "
        "<code>_unused_sibling_submodule_imports</code>, sketched in the review). Only "
        "<code>codecov/project</code> red. Your local review: the 4 primer hits are true positives; an "
        "<code>__all__</code> false positive and a one-line <code>import a.x, a.y</code> false negative "
        "remain.",
        "Waiting on the author.",
    ),
    11370: (
        "author",
        "waiting",
        "confirmed",
        "One red check. Reviewed once by a maintainer, no follow-up from the author since August.",
        "Ping.",
    ),
    11241: (
        "approve",
        "held",
        "confirmed",
        "Conflicting, no CI, four reviews deep. Author replied end of August. 23 November: the author came back, resolved the merge conflict with #11080 (291e5a24) and marked your three threads resolved (addressed in d9fcdc8). Runs held.",
        "Approve the run, then re-review your three threads.",
    ),
    11255: (
        "author",
        "waiting",
        "confirmed",
        "Changes requested, no CI run, author's last reply in mid-August.",
        "Waiting on the author.",
    ),
    11194: (
        "author",
        "waiting",
        "feature",
        "636 lines adding a whole new docparams message, conflicting, three red checks, zero reviews.",
        "Say up front whether a new W9022 is wanted; do not read 636 lines first.",
    ),
    10749: (
        'author',
        'waiting',
        'feature',
        '889 lines over 17 files: new type-annotations checker by qequ (trusted). Pierre asked (2025-12-02) to move it to pylint/extensions; changes requested 2026-05-25, last commit 2026-06-11, silent since. A new checker is one unit: no artificial split.',
        'Take over (apply the May suggestions, keep it an extension) or ping qequ.',
    ),
    11398: (
        "author",
        "waiting",
        "confirmed",
        "Released: one check red out of 49. 23 lines on the confirmed "
        "<code>consider-using-f-string</code> false positive.",
        "Point the author at the red check.",
    ),
    11411: (
        "author",
        "waiting",
        "confirmed",
        "Released: 2 checks red out of 48, patch coverage 85%, and no changelog fragment. 25 November: hereiszepedro reviewed (also fixes 8419): duplicate message when astroid already infers the annotated name, plus two more findings. Author's move.",
        "Waiting on the author.",
    ),
    11450: (
        "author",
        "waiting",
        "feature",
        "You asked on 25 September whether the regex approach extends to other names, like pylint's own "
        "message names.",
        "Waiting on the author's answer.",
    ),
    11475: (
        "author",
        "waiting",
        "feature",
        "Green, but you asked on 26 September to cover two related issues too: 123 lines for a message "
        "that only fires next to an import error.",
        "Waiting on the author.",
    ),
    11223: (
        "author",
        "rebase",
        "confirmed",
        "Conflicts with main since #11011 landed the ignore-paths pruning and the sorted walk on 27 "
        "September. The package-root discovery part is still its own.",
        "Ask for a rebase onto #11011, keeping only the package-root fix.",
    ),
    # ---- decide first -----------------------------------------------------
    12133: (
        "decide",
        "breaking",
        "bug",
        "Exit 32 for an unrecognized option in a config file (now exit 0 + unrecognized-option). Fragment 7170.breaking. Same family as 12114 (non-zero exit for unknown-option-value, #8457).",
        "Decide with 12114: breaking exit-code change in 4.3 or 5.0.",
    ),
    12113: (
        "decide",
        "scope",
        "bug",
        "New by mayoka0 for issue 3888: a disable pragma on a function header leaked to the whole body; now scoped to the header. message_state_handler.py +12/-7, file_state.py +14. Pragma scoping touches every disable: primer decides. Diff read 22 December: clean, ASCII only, no CI or config files. Runs held. AI review 22 December (review-12113.md): main is inconsistent (def g(): header only; def f(\n): whole body); PR makes all function headers header-only, which un-silences body messages on ): lines and adds useless-suppression, while class and if headers stay block-wide. 52 primer files with such pragmas: zero diff.",
        "Decide: header-only for functions and classes, or whole block like classes.",
    ),
    12117: (
        "decide",
        "new check",
        "feature",
        "New by k9ddo for issue 3215: new check for constant boolean assignments with unreachable operands (basic_checker.py +22, doc examples). New message: name and need to settle.",
        "Decide whether the check is wanted and its name.",
    ),
    12114: (
        "decide",
        "breaking",
        "feature",
        "New by k9ddo for issue 8457: unknown-option-value now gives a non-zero exit code (fragment typed breaking). run.py +3/-1, test_self. Changes CI outcomes for users with stale options.",
        "Decide whether this breaking change fits 4.3 or waits for 5.0.",
    ),
    12119: (
        "decide",
        "license",
        "maintenance",
        "New by sandrobonazzola: LICENSE text refreshed to the current GPLv2 file (FSF postal address replaced by URL), plus a contributors alias. Legal text: maintainer call, not code review.",
        "Decide whether to take the refreshed LICENSE text.",
    ),
    12108: (
        "decide",
        "issue",
        "fp",
        "New by plalwani5, closes 8179 (Proposal, Needs decision): consider-using-augmented-assign skips % string formatting. code_style.py +12/-7. Diff read 21 December: clean, ASCII only, no CI or config files. Part of a burst (21 December, 00:49-05:48): mayoka0 opened 4 PRs, plalwani5 3 pylint + 3 astroid in the same minute; check for AI-generated churn.",
        "Decide 8179 first, then approve the runs.",
    ),
    12107: (
        "decide",
        "issue",
        "fp",
        "New by plalwani5, closes 5091 (FP, Needs decision): invalid-envvar-value/default accept inferred str instances. stdlib.py +5/-13. Diff read 21 December: clean, ASCII only, no CI or config files. Part of a burst (21 December, 00:49-05:48): mayoka0 opened 4 PRs, plalwani5 3 pylint + 3 astroid in the same minute; check for AI-generated churn.",
        "Decide 5091 first (accept builtins.str instances?), then approve the runs.",
    ),
    11996: (
        "decide",
        "design",
        "feature",
        "disable-next now covers every line of the following statement (multi-line def signatures split by formatters). Closes 7601 (High priority, Regression, Needs PR, only PR). Tokenize-based statement ranges in file_state.py. +227/-32, diff read clean. Runs approved 13 December evening. CI green 13 December evening. Pierre requested changes 18:52 and labelled Needs decision. Author documented the statement scope and added tests 14 December (eb50a7fca), read clean; overlaps 12020 (same files).",
        "Decide the disable-next scope, then approve runs.",
    ),
    11778: (
        "decide",
        "dup pair",
        "dup",
        "27 lines by denysherych3 for issue 11353 (FP): <code>reimported</code> for <code>from . import json as my_json</code> next to <code>import json</code>. Resolves the relative base to its absolute name, the more precise of the two PRs (primer removes 3 true flask FPs). 24 November: the author said they would close it in favour of 11377 (opened earlier, skips every relative import, so it would hide a real reimport) and reported one remaining case there (relative import inside a function). Still open.",
        "Decide which one to keep: ask denysherych3 to keep 11778 open (more precise) and close 11377, or take 11377 with the precise resolution.",
    ),
    11854: (
        "decide",
        "dup",
        "duplicate",
        "New (20 November), 160 lines by ghanashyam03 for issue 11843 (FP, <code>missing-type-doc</code> with positional-only parameters). #11845 by mmporong fixes the same issue since 18 November, is green and its primer removes the flask false positive. This one rewrites <code>args_with_annotation</code> loop by loop with <code>zip_longest</code>; larger and later. Not read for CI abuse (no run to approve). Proposed labels: False Positive, Optional Checkers, Duplicate.",
        "Close in favour of #11845 (AGENTS.md rule: one open PR per issue).",
    ),
    11678: (
        "decide",
        "design",
        "feature",
        "513 lines by soodoku for issue 11677 (filed the same minute): an <code>ignore-local-names</code> option so <code>duplicate-code</code> matches blocks that differ only by renamed locals. One of 3 issue+PR pairs this account opened within 9 minutes on 18 October. Pushed 2 November: primer no effect, <code>codecov/patch</code> red (5 lines), and it now conflicts with main (#11680/#11682 touched symilar).",
        "Decide whether the option is wanted before reading 513 lines.",
    ),
    11601: (
        "decide",
        "design",
        "feature",
        "New, 145 lines for issue 10731: report <code>no-value-for-parameter</code> on a method call when the "
        "receiver is Uninferable but annotated, by inferring the instance from the annotation. Pylint does not "
        "infer from annotations elsewhere, so this is a design shift. Same author as astroid #3359 (closed as a "
        "duplicate).",
        "Decide whether annotation-based inference belongs in pylint (or astroid) before running CI.",
    ),
    11587: (
        "decide",
        "lib-specific",
        "feature",
        "New, 237 lines for issue 9090 (1 reaction, <em>Lib specific</em>): teach "
        "<code>unexpected-keyword-arg</code> about Pydantic field aliases (<code>Field(alias=)</code>, "
        "<code>validation_alias</code>, <code>AliasChoices</code>). Pydantic-specific knowledge in core "
        "pylint; astroid synthesizes the dataclass <code>__init__</code>.",
        "Decide whether this belongs in pylint, an astroid brain, or a pydantic plugin before running "
        "CI.",
    ),
    11502: (
        "decide",
        "design",
        "feature",
        "Issue 8912: render the real <code>--enable</code>/<code>--disable</code> defaults in "
        "all-options. You objected to the long list; the author answered on 30 September (ruff and "
        "eslint use rule prefixes and presets) and reworked it. The CI run is held.",
        "Settle what the page should list, then approve the run.",
    ),
    11539: (
        "decide",
        "close?",
        "feature",
        "227 lines of annotation changes across 8 files for issue 11524 (no runtime defect). Part of a "
        "burst of 4 PRs from the same new account in one day.",
        "Decide whether issue 11524 is wanted at all before reviewing 227 lines.",
    ),
    10600: (
        "decide",
        "needs decision",
        "feature",
        "A maintainer's own PR for a new CodeStyle check, one red check, <em>Needs decision</em> since 2025.",
        "This is a maintainer-to-maintainer decision, not a review. Settle it.",
    ),
    10658: (
        "decide",
        "needs decision",
        "feature",
        "Six red checks; the issue carries <em>Needs decision</em>. Overlaps 10962 exactly.",
        "Decide the <code>len()</code>-versus-zero question once and close whichever PR loses.",
    ),
    10962: (
        "decide",
        "needs decision",
        "feature",
        "Eleven red checks, marked <em>Blocked</em>, targeting the same issue as 10658.",
        "Same decision as 10658. Two contributors are waiting on one call.",
    ),
    10793: (
        "decide",
        "needs decision",
        "feature",
        "Eight red checks, no reviews, <em>Needs decision</em> on the issue since 2025.",
        "Decide whether the message is wanted before anyone rebases it.",
    ),
    10759: (
        "decide",
        "blocked",
        "feature",
        "SARIF reporter, 16 reviews, one red check, <em>Blocked</em>. The author is still responsive.",
        "The blocker needs naming. Sixteen rounds without one is a process failure, not the author's.",
    ),
    10619: (
        "decide",
        "wip",
        "feature",
        "A maintainer's own WIP draft for a default message set; the issue needs a specification first.",
        "Specification before code. Related to your own preset work — keep them in one place.",
    ),
    9967: (
        "decide",
        "needs decision",
        "feature",
        "Source-roots fallback, conflicting, no CI, no reviews; the issue carries <em>Needs decision</em>.",
        "Decide the fallback semantics, then ask for a rebase — not the other way round.",
    ),
    11393: (
        "decide",
        "close?",
        "feature",
        "Rebased and released again, but it is 12 lines of test that <b>pins the current false positive "
        "as expected output</b>. The author confirmed it fixes nothing.",
        "Decide whether a reproducer that expects the bug is worth merging; otherwise close it.",
    ),
    11439: (
        "decide",
        "needs decision",
        "feature",
        "97 lines on generic Protocol subscription. The issue was classed as needing a spec first.",
        "Agree on the expected behaviour in the issue before approving a run.",
    ),
    # ---- stale ------------------------------------------------------------
    11277: (
        "stale",
        "close?",
        "duplicate",
        "Draft with no CI and no comment; <b>the issue it closes was closed as a duplicate today</b>.",
        "Close it, pointing at the surviving issue.",
    ),
    10333: (
        "stale",
        "abandoned",
        "duplicate",
        "Changes requested in April 2025, no reply since. One of the two issues it claims is already closed.",
        "Take over or close.",
    ),
    10190: (
        "stale",
        "abandoned",
        "unrepro",
        "Marked <em>Work in progress</em>, no CI, no reviews, last touched by a maintainer in March 2025.",
        "Close with thanks; the issue stays open.",
    ),
    9806: (
        "stale",
        "abandoned",
        "unrepro",
        "31 lines of pyreverse docs, two maintainer reviews, author gone since 2024.",
        "Rewrite the 31 lines yourself — faster than another ping.",
    ),
    9721: (
        "stale",
        "abandoned",
        "unrepro",
        "Out-of-source linting, no reviews in two years, conflicting, <em>Needs take over</em>.",
        "Take over or close.",
    ),
    9693: (
        "stale",
        "abandoned",
        "unrepro",
        "A test that documents a pyreverse gap. Mergeable, no CI, author gone since 2024.",
        "The test alone has value — take it over.",
    ),
    5401: (
        "stale",
        "abandoned",
        "feature",
        "The pylintd daemon, opened in 2021, conflicting, no CI.",
        "Close it. Four years is an answer.",
    ),
}

LANE_ORDER = ["merge", "review", "approve", "retrigger", "author", "decide", "stale"]

missing = sorted(
    n for n, r in rows.items() if n not in V and not r["a"].startswith("app/")
)
extra = sorted(n for n in V if n not in rows)
assert not missing, f"no verdict for {missing}"
assert not extra, f"verdict for a closed PR: {extra}"


# A PR labelled "Needs review" waits on another maintainer: nothing you can
# do about it, so it sits with the ones waiting on their author.
WAITING_ON_SOMEONE_ELSE = "Needs review"


def lane_of(n: int) -> str | None:
    lane = V.get(n, (None,))[0]
    if lane in ("merge", "review", "approve") and any(
        label.startswith(WAITING_ON_SOMEONE_ELSE) for label in rows[n]["labels"]
    ):
        return "author"
    return lane


E = html.escape


def issue_cell(links: list) -> str:
    if not links:
        return '<span class="repro na">no linked issue</span>'
    out = []
    for number, _state, _labels in links:
        info = issues.get(number, {})
        state = info.get("state", "?")
        reason = info.get("state_reason") or ""
        labels = info.get("labels", [])
        kinds = ("Crash", "False Positive", "False Negative", "Bug", "Enhancement")
        sought = ("Help wanted", "Good first issue", "Hacktoberfest", "High priority")
        kind = next((name for name in labels if name.startswith(kinds)), "")
        wanted = [name for name in labels if name.startswith(sought)]
        cls = "no" if state == "closed" else "yes"
        tail = f" — {E(reason)}" if state == "closed" and reason else ""
        bits = [f'<span class="repro {cls}">#{number} {E(state)}{tail}</span>']
        if kind:
            bits.append(f'<span class="lab">{E(kind)}</span>')
        for w in wanted:
            bits.append(f'<span class="lab">{E(w)}</span>')
        out.append("".join(bits))
    return "".join(out)


# Category first, then High priority, then reactions on the open linked
# issues, then the most recently updated. Read from the PR labels, falling
# back to the labels of its linked issues.
# Type order, after trust and regression: crash, bug (performance counts as
# one), false positive, false negative, new feature, polishing, then a
# discussion or controversial topic, whatever its type.
CATEGORIES = (
    "Crash",
    "Bug",
    "False Positive",
    "False Negative",
    "Enhancement",
)
KIND_NAMES = (
    "crash",
    "bug / perf",
    "false positive",
    "false negative",
    "enhancement",
    "polishing",
    "discussion",
    "other",
)
POLISHING = ("Documentation", "Maintenance", "Skip news")
DISCUSSION = (
    "Needs decision",
    "Needs specification",
    "Needs design proposal",
    "Discussion",
)


# Impact measured by the primer (primer_effect_fetch.py): messages the PR
# removes from or adds to real projects. An item found in the comments of
# NOISE_PRS or more PRs is primer noise (astropy ndarray.mask, music21 "id",
# pandas line moves) and does not count; "changed" items are moves or wording.
NOISE_PRS = 3
PRIMER_FILE = HERE / "primer_effect.json"
# Authors with a PR merged before LLM-written code was common (trusted_fetch.py).
TRUSTED_FILE = HERE / "trusted.json"
TRUSTED = (
    {login for login, date in json.loads(TRUSTED_FILE.read_text()).items() if date}
    if TRUSTED_FILE.exists()
    else set()
)
PRIMER = json.loads(PRIMER_FILE.read_text()) if PRIMER_FILE.exists() else {}
AI_REVIEWS_FILE = HERE / "ai_reviews.json"
AI_REVIEWS = (
    {int(k): v for k, v in json.loads(AI_REVIEWS_FILE.read_text()).items()}
    if AI_REVIEWS_FILE.exists()
    else {}
)
AI_REVIEW_WORDS = {
    "ready": ("AI review draft ready to post", "no"),
    "stale": ("AI review draft stale: pushed since", "yes"),
    "posted": ("your review posted, no push since", "na"),
    "rereview": ("pushed since your review: AI re-review", "yes"),
    "none": ("no AI review yet", "na"),
}


def ai_review(n: int) -> str:
    """Offline AI review state of a PR (see ai_review_fetch.py)."""
    return AI_REVIEWS.get(n, {}).get("status", "none")
_seen: dict = {}
for _effect in PRIMER.values():
    for _item in {tuple(i) for i in _effect["items"]}:
        _seen[_item] = _seen.get(_item, 0) + 1
NOISE = {item for item, count in _seen.items() if count >= NOISE_PRS}


def primer(n: int) -> dict | None:
    """Non-noise primer effect of a PR: counts and projects per direction."""
    effect = PRIMER.get(str(n))
    if effect is None:
        return None
    out: dict = {"date": effect["date"], "added": {}, "removed": {}}
    for item in effect["items"]:
        project, kind, _symbol, _message = item
        if kind in ("added", "removed") and tuple(item) not in NOISE:
            out[kind][project] = out[kind].get(project, 0) + 1
    return out


def impact(n: int, category: int) -> int:
    """Messages fixed on real code: removed ones for a fix, added for a false negative."""
    effect = primer(n)
    if effect is None:
        return 0
    # Net: a fix that also adds messages may be trading one false positive
    # for another, or the primer ran on a base far behind main.
    wanted, unwanted = ("added", "removed") if category == 3 else ("removed", "added")
    net = sum(effect[wanted].values()) - sum(effect[unwanted].values())
    return max(net, 0) if category <= 3 else 0


def primer_words(n: int) -> str:
    effect = primer(n)
    if effect is None:
        return ""
    if not effect["added"] and not effect["removed"]:
        return f"primer: no effect beyond noise ({effect['date']})"
    parts = []
    for kind, sign in (("removed", "−"), ("added", "+")):
        if effect[kind]:
            total = sum(effect[kind].values())
            where = ", ".join(
                f"{p} {c}" for p, c in sorted(effect[kind].items(), key=lambda x: -x[1])
            )
            parts.append(f"{sign}{total} ({where})")
    return f"primer: {' '.join(parts)} ({effect['date']})"


def all_labels(n: int) -> list[str]:
    labels = list(rows[n]["labels"])
    for number, _state, _labels in rows[n]["links"]:
        labels.extend(issues.get(number, {}).get("labels", []))
    return labels


def kind(n: int) -> int:
    """Index in KIND_NAMES of the PR's type, discussion labels ignored."""
    labels = all_labels(n)
    found = {c for c in CATEGORIES for name in labels if name.startswith(c)}
    if any(name.startswith("performance") for name in labels):
        found.add("Bug")
    # Many false-positive issues also carry "Bug": the FP/FN label is the
    # more precise kind, so "Bug" only counts when neither is present.
    if found & {"False Positive", "False Negative"}:
        found.discard("Bug")
    if found:
        return min(CATEGORIES.index(c) for c in found)
    if any(name.startswith(POLISHING) for name in labels):
        return KIND_NAMES.index("polishing")
    return KIND_NAMES.index("other")


def priority(n: int) -> tuple:
    r = rows[n]
    linked = [issues.get(number, {}) for number, _state, _labels in r["links"]]
    labels = list(r["labels"])
    for info in linked:
        labels.extend(info.get("labels", []))
    category = kind(n)
    if any(name.startswith(DISCUSSION) for name in labels):
        category = KIND_NAMES.index("discussion")
    high = any(name.startswith("High priority") for name in labels)
    reactions = sum(
        info.get("reactions", 0) for info in linked if info.get("state") == "open"
    )
    # Impact inside a category: one reaction is one user who hit it, one
    # primer message is one hit in a real project's code; both count alike.
    # A trusted contributor's PR goes first: it costs far less to review.
    # A regression breaks code that used to pass: it goes before any category.
    regression = any("regression" in name.lower() for name in labels) or bool(
        n in V and re.search(r"\bregression (since|in|from)\b", V[n][3], re.I)
    )
    return (
        r["a"] not in TRUSTED,
        not regression,
        category,
        not high,
        -(reactions + impact(n, category)),
        -reactions,
        "".join(chr(0x10FFFF - ord(c)) for c in r["updated"]),
    )


# PRs whose new tests were run with the source files reset to main (they must
# fail) and with the PR merged into main (they must pass): n -> date checked.
TESTED = {
    n: "2026-10-22"
    for n in (
        11648,
        11654,
        11655,
        11657,
        11659,
        11660,
        11661,
        11666,
        11667,
        11670,
        11672,
        11673,
        11675,
        11676,
        11678,
        11680,
        11682,
        11683,
        11687,
        11690,
        11691,
        11692,
        11693,
        11694,
        11695,
        11697,
        11698,
        11703,
        11704,
        11708,
    )
}
TESTED.update({n: "2026-10-24" for n in (11726, 11727, 11728)})
TESTED.update({n: "2026-10-24" for n in (11731, 11732, 11733, 11735)})
TESTED.update({n: "2026-10-25" for n in (11737, 11740)})
TESTED.update({n: "2026-10-26" for n in (11711, 11715)})


def category_name(n: int) -> str:
    return KIND_NAMES[priority(n)[2]]


CI_WORDS = {
    "green": ("all green", "no"),
    "failing": ("red", "yes"),
    "running": ("running", "na"),
    "not-run": ("never ran", "yes"),
    "awaiting-approval": ("held for approval", "yes"),
}

body = []
for lane in LANE_ORDER:
    label, stripe, rubric = LANES[lane]
    members = [n for n in rows if lane_of(n) == lane]
    members.sort(key=priority)
    body.append(
        f'<section class="lane" data-lane="{lane}">'
        f'<h2 style="--stripe: {stripe}">{E(label)} <span class="count">{len(members)}</span></h2>'
        f'<p class="rubric">{rubric}</p>'
        f'<div class="scroll"><table><thead><tr>'
        f"<th>PR</th><th>What</th><th>State</th><th>Why it sits here</th><th>Next move</th>"
        f"</tr></thead><tbody>"
    )
    for n in members:
        r = rows[n]
        _lane, chip, chip_cls, finding, action = V[n]
        ci_word, ci_dot = CI_WORDS[r["ci"]]
        fails = f" ({r['cifail']} failing)" if r["cifail"] else ""
        conflict = (
            '<span class="lab">conflicting</span>'
            if r["merge"] == "CONFLICTING"
            else ""
        )
        draft = '<span class="lab">draft</span>' if r["draft"] else ""
        tested = (
            f'<span class="repro no">tests fail on main, pass with PR ({TESTED[n]})</span>'
            if n in TESTED
            else ""
        )
        reviewers = ", ".join(r["mrev"]) if r["mrev"] else "none"
        body.append(
            "<tr>"
            f'<td class="id"><a href="https://github.com/pylint-dev/pylint/pull/{n}">#{n}</a>'
            f'<span class="date">{E(r["a"])}{" · trusted" if r["a"] in TRUSTED else ""}</span>'
            f'<span class="date">{E(r["created"])} → {E(r["updated"])}</span></td>'
            f'<td class="what"><span class="t">{E(r["t"])}</span>'
            f'<span class="msg">{r["size"]} lines · {r["files"]} files</span>{draft}{conflict}'
            f'<span class="lab">{E(category_name(n))}</span></td>'
            f'<td class="verdict"><span class="chip {chip_cls}">{E(chip)}</span>'
            f"{tested}"
            + (
                f'<span class="repro na">{E(primer_words(n))}</span>'
                if primer_words(n)
                else ""
            )
            + f'<span class="repro {ci_dot}">CI {ci_word}{fails}</span>'
            f'<span class="repro na">reviewed by {E(reviewers)}</span>'
            f'<span class="repro {AI_REVIEW_WORDS[ai_review(n)][1]}">'
            f"{E(AI_REVIEW_WORDS[ai_review(n)][0])}</span>"
            f'{issue_cell(r["links"])}</td>'
            f'<td class="finding">{finding}</td>'
            f'<td class="action">{action}</td>'
            "</tr>"
        )
    body.append("</tbody></table></div></section>")

# "To do now": the few items worth acting on today, in priority order. A held
# run is only worth approving for a crash, a bug, a High priority item or an
# issue with at least two reactions; the rest of the approve lane can wait.
TODO_REVIEW = 8
TODO_APPROVE = 8
APPROVE_LOOP = (
    'for pr in {numbers}; do sha=$(gh pr view "$pr" --repo pylint-dev/pylint --json headRefOid '
    '--jq .headRefOid); gh api "repos/pylint-dev/pylint/actions/runs?head_sha=$sha&amp;'
    "status=action_required\" --jq '.workflow_runs[].id' | xargs -I{{}} gh api -X POST "
    '"repos/pylint-dev/pylint/actions/runs/{{}}/approve"; done'
)


def lane_members(lane: str) -> list:
    return sorted((n for n in rows if lane_of(n) == lane), key=priority)


def worth_a_run(n: int) -> bool:
    untrusted, not_regression, category, not_high, _score, minus_reactions, _ = priority(n)
    # A trusted contributor's run is always worth it: cheapest review there is.
    return not untrusted or not not_regression or category <= 1 or not not_high or minus_reactions <= -2




def why(
    category: int, high: bool, reactions: int, refs: list, ci: str, extra: list
) -> str:
    """The reasons behind an item's place, in the order the ranking uses them."""
    parts = [KIND_NAMES[category]]
    if high:
        parts.append("High priority")
    if reactions:
        parts.append(
            f"{reactions} reaction{'s' * (reactions > 1)} on {', '.join(refs)}"
        )
    parts.append(f"CI {CI_WORDS[ci][0]}")
    parts.extend(extra)
    return " · ".join(parts)


def todo_item(n: int) -> str:
    r = rows[n]
    _untrusted, _not_regression, category, not_high, _score, minus_reactions, _ = priority(n)
    refs = [
        f"#{number}"
        for number, _s, _l in r["links"]
        if issues.get(number, {}).get("state") == "open"
        and issues.get(number, {}).get("reactions")
    ]
    extra = [f"reviewed by {', '.join(r['mrev'])}"] if r["mrev"] else []
    if r["a"] in TRUSTED:
        extra.insert(0, f"trusted contributor ({r['a']})")
    if n in TESTED:
        extra.append("tests fail on main, pass with the PR")
    if primer_words(n):
        extra.append(primer_words(n))
    return (
        f'<li><a href="https://github.com/pylint-dev/pylint/pull/{n}">#{n}</a> '
        f'<span class="k">{E(category_name(n))}</span>{E(r["t"])} '
        f'<span class="do">— {V[n][4]}</span>'
        f'<span class="why">Why here: {why(category, not not_high, -minus_reactions, refs, r["ci"], extra)}</span>'
        "</li>"
    )


todo_approve = [
    n
    for n in lane_members("approve")
    if rows[n]["ci"] == "awaiting-approval" and worth_a_run(n)
][:TODO_APPROVE]


TAKEOVER_ACTION = "Take over: push the missing change to the branch, or close it."


def waiting_on_author(n: int) -> bool:
    """The next move is the author's: requested changes, red CI, or gone."""
    return lane_of(n) in ("author", "stale")


def needs_takeover(n: int) -> bool:
    return waiting_on_author(n) and takeover.needs_takeover(
        "pylint", n, rows[n]["labels"]
    )


# Waiting on the author: left out of the to-do list, since there is nothing to
# do, until the author has been silent long enough for a take-over. Then it
# comes back right after the merges, when it is worth the time (crash or bug,
# High priority, two reactions, or a milestone).
todo_takeover = sorted(
    (
        n
        for n in rows
        if n in V and needs_takeover(n) and (worth_a_run(n) or rows[n].get("milestone"))
    ),
    key=priority,
)[:TODO_REVIEW]


def takeover_item(n: int) -> str:
    r = rows[n]
    _untrusted, _not_regression, category, not_high, _score, minus_reactions, _ = priority(n)
    refs = [
        f"#{number}"
        for number, _s, _l in r["links"]
        if issues.get(number, {}).get("state") == "open"
        and issues.get(number, {}).get("reactions")
    ]
    extra = [takeover.describe("pylint", n, r["labels"])]
    if r.get("milestone"):
        extra.append(f"milestone {r['milestone']}")
    return (
        f'<li><a href="https://github.com/pylint-dev/pylint/pull/{n}">#{n}</a> '
        f'<span class="k">{E(category_name(n))}</span>{E(r["t"])} '
        f'<span class="do">— {TAKEOVER_ACTION}</span>'
        f'<span class="do">Last verdict: {V[n][4]}</span>'
        f'<span class="why">Why here: {why(category, not not_high, -minus_reactions, refs, r["ci"], extra)}</span>'
        "</li>"
    )


todo = [
    '<section class="todo"><h2>To do now</h2>'
    '<p class="rubric">Ordered by what unblocks a release or a user first: merges cost one click and ship '
    "fixes, reviews of green pull requests come next, then runs worth releasing, then decisions. Inside "
    "each step the order is the lanes' ranking: crash or performance, bug, false positive, false "
    "negative, enhancement; then High priority; then impact: reactions on the open linked issues plus "
    "the net messages the primer says a fix removes from real projects (adds, for a false negative), "
    "one point each, leaving out items that show up in three or more pull requests' primer comments, which "
    "are noise. "
    "A held run is only listed for a crash, a bug, High priority or two reactions. "
    f"Pull requests waiting on their author are left out until the author has been silent for "
    f"{takeover.TAKEOVER_DAYS} days (or the PR is labelled Needs take over): then they need you again "
    "and come back right after the merges.</p>"
]
# Step 0: the labels this pass proposes. They already count in the ranking
# below, so one run both categorizes and prioritizes.
_astroid_known = {}
if (HERE / "astroid_queue_data.json").exists():
    _astroid_known = {
        p["n"]: p["labels"]
        for p in json.loads((HERE / "astroid_queue_data.json").read_text())["prs"]
    }
_label_cmds = [
    proposed_labels.command(repo, number, kind, labels)
    for repo, known in (("pylint", ON_GITHUB), ("astroid", _astroid_known))
    for number, kind, labels in proposed_labels.pending(repo, known)
]
if _label_cmds:
    todo.append(
        '<h3>0. Labels to apply</h3><p class="rubric">Proposed in this pass and already counted in '
        "the ranking below. Run once; the next refresh drops them from this list.</p>"
        f"<pre>{E(chr(10).join(_label_cmds))}</pre>"
    )
# Release focus: the minor release being driven now. Its date is set by one
# gate (an astroid PR waiting on another maintainer's review); everything else
# rides along if it is merged before the gate opens, and moves to the next
# patch milestone otherwise. None of the ride-along items may hold the release.
RELEASE = (
    None  # 4.2.0 shipped 2026-12-09; set a dict like the 4.2.0 one for the next minor.
)
RELEASE_RIDE_ALONG = 10
release_shown: set = set()
release_astroid_shown: set = set()


def _gate_item(
    url: str, ref: str, kind: str, title: str, action: str, why_text: str
) -> str:
    return (
        f'<li><a href="{url}">{E(ref)}</a> <span class="k">{E(kind)}</span>{E(title)} '
        f'<span class="do">— {action}</span><span class="why">Why here: {why_text}</span></li>'
    )


if RELEASE:
    import astroid_queue

    _astroid_prs = sorted(astroid_queue.load_data()["prs"], key=astroid_queue.priority)
    pylint_v, astroid_v = RELEASE["pylint"], RELEASE["astroid"]
    gate_open = RELEASE.get("gate_open", False)
    todo.append(
        f"<h3>0. Release pylint {E(pylint_v)} with astroid {E(astroid_v)}</h3>"
        + (
            f'<p class="rubric">astroid {E(astroid_v)} is out: release as soon as the gate below '
            "is done. Until then, merge only what is one click away (the milestone items, then the "
            f"ready list below; all ship in {E(pylint_v)}). Whatever needs more review moves to "
            "the next milestone, it never holds the release.</p>"
            if gate_open
            else '<p class="rubric">The release date is set by the gate below, nothing else. Until it opens, '
            "merge as many fixes as possible: the milestone items first, then the best-ranked ready "
            "pull requests (all fixes merged before the cut ship in "
            f"{E(pylint_v)}). When the gate opens, release at once: whatever "
            "is not merged moves to the next patch milestone, it never holds the release.</p>"
        )
        + "<h4>Gate (in order)</h4><ol>"
        + "".join(_gate_item(*g) for g in RELEASE["gate"])
        + "</ol>"
    )

    # Astroid fixes ride along in astroid's own release: the ones in its milestone.
    in_astroid = [
        p
        for p in _astroid_prs
        if p.get("milestone") == astroid_v and p["a"] != DATA["owner"] and not gate_open
    ]
    ready = sorted(
        (
            p
            for p in in_astroid
            if astroid_queue.lane(p) not in astroid_queue.AUTHOR_LANES
            or astroid_queue.needs_takeover(p)
        ),
        # One-click merges first, then reviews, then runs to release.
        key=lambda p: (
            (
                ["merge", "review", "approve"].index(astroid_queue.lane(p))
                if astroid_queue.lane(p) in ("merge", "review", "approve")
                else 3
            ),
            astroid_queue.priority(p),
        ),
    )
    waiting = [p for p in in_astroid if p not in ready]
    if ready:
        todo.append(f"<h4>Into astroid {E(astroid_v)} before the gate</h4><ol>")
        for p in ready:
            release_astroid_shown.add(p["n"])
            category = astroid_queue.priority(p)[3]
            action = RELEASE["astroid_notes"].get(p["n"]) or (
                TAKEOVER_ACTION
                if astroid_queue.needs_takeover(p)
                else astroid_queue.LANES[astroid_queue.lane(p)][3]
            )
            todo.append(
                f'<li><a href="https://github.com/pylint-dev/astroid/pull/{p["n"]}">astroid #{p["n"]}</a> '
                f'<span class="k">{E(KIND_NAMES[category])}</span>{E(p["t"])} '
                f'<span class="do">— {E(action)}</span>'
                f'<span class="why">Why here: {E(astroid_queue.why(p))}</span></li>'
            )
        todo.append("</ol>")
    if RELEASE["astroid_commands"]:
        todo.append(f"<pre>{E(chr(10).join(RELEASE['astroid_commands']))}</pre>")
    if waiting:
        todo.append(
            '<p class="rubric">Waiting on their author, move to the next astroid patch milestone at the cut '
            "unless they come back: "
            + ", ".join(
                f'<a href="https://github.com/pylint-dev/astroid/pull/{p["n"]}">#{p["n"]}</a> {E(p["t"])}'
                for p in waiting
            )
            + ".</p>"
        )
        release_astroid_shown.update(p["n"] for p in waiting)

    gate_prs = {
        int(g[0].rsplit("/", 1)[1]) for g in RELEASE["gate"] if "/pull/" in g[0]
    }
    release_shown.update(gate_prs)
    in_pylint = [
        n
        for n, r in rows.items()
        if r.get("milestone") == pylint_v and n in V and n not in gate_prs
    ]
    ready_pylint = sorted(
        (
            n
            for n in in_pylint
            if (not waiting_on_author(n) or needs_takeover(n))
            and n not in RELEASE["own"]
        ),
        key=priority,
    )
    waiting_pylint = sorted(
        (n for n in in_pylint if n not in ready_pylint and n not in RELEASE["own"]),
        key=priority,
    )
    todo.append(f"<h4>pylint {E(pylint_v)} milestone</h4><ol>")
    todo.extend(
        (takeover_item if needs_takeover(n) else todo_item)(n) for n in ready_pylint
    )
    todo.extend(
        _gate_item(
            f"https://github.com/pylint-dev/pylint/pull/{n}", f"#{n}", "yours", *fields
        )
        for n, fields in RELEASE["own"].items()
    )
    todo.append("</ol>")
    if waiting_pylint:
        todo.append(
            '<p class="rubric">Waiting on their author, move to the next patch milestone at the cut: '
            + ", ".join(
                f'<a href="https://github.com/pylint-dev/pylint/pull/{n}">#{n}</a> {E(rows[n]["t"])}'
                for n in waiting_pylint
            )
            + ".</p>"
        )
    release_shown.update(in_pylint)

    # Ride along: the best-ranked ready PRs outside the milestone. Set the
    # milestone when merging so the release notes find them.
    ride = [
        n
        for n in lane_members("merge")
        + ([] if gate_open else lane_members("review"))
        + [
            m
            for m in lane_members("review")
            if gate_open
            and V[m][4].startswith("Merge")
            and not V[m][4].startswith("Merge main")
        ]
        if n not in release_shown
    ][:RELEASE_RIDE_ALONG]
    if ride:
        todo.append(
            (
                '<h4>Ride along: one click before the release</h4><p class="rubric">Approved, or '
                "green and reviewed so only the merge is left, best-ranked first."
                if gate_open
                else '<h4>Ride along if reviewed before the gate</h4><p class="rubric">Green and '
                "waiting on you, best-ranked first."
            )
            + f" Set milestone {E(pylint_v)} when merging.</p><ol>"
        )
        todo.extend(todo_item(n) for n in ride)
        todo.append("</ol>")
        release_shown.update(ride)

# Backports come first: the fix is already reviewed on main, and the patch
# release only ships what got merged on the maintenance branch. The bot's PRs
# have no verdict and are not in any lane, so they are listed from the data.
backports = sorted(n for n, r in rows.items() if r["a"] == "app/pylint-backport")
if backports:
    todo.append("<h3>0. Backports</h3><ol>")
    for n in backports:
        r = rows[n]
        action = {
            "green": "Approve and merge.",
            "awaiting-approval": "Approve the run, then merge.",
            "failing": "Look at the failure: a conflict with the maintenance branch or a missing earlier backport.",
        }.get(r["ci"], "Merge once CI is green.")
        todo.append(
            f'<li><a href="https://github.com/pylint-dev/pylint/pull/{n}">#{n}</a> '
            f'<span class="k">backport</span>{E(r["t"])} <span class="do">— {action}</span>'
            f'<span class="why">Why here: the fix is merged on main and only reaches users in the next '
            f"patch release once this is merged · CI {CI_WORDS[r['ci']][0]} · opened {E(r['created'])}</span></li>"
        )
    todo.append("</ol>")
# The open pull requests of the next patch milestone come next: the release
# waits on them, whatever their lane or category.
patch_milestones = sorted(
    {
        r.get("milestone", "")
        for r in rows.values()
        if re.fullmatch(r"\d+\.\d+\.[1-9]\d*", r.get("milestone", ""))
    },
    key=lambda title: tuple(map(int, title.split("."))),
)
if RELEASE:
    # A patch of the minor being released waits for it: its items ride along above.
    patch_milestones = [
        m
        for m in patch_milestones
        if not m.startswith(RELEASE["pylint"].rsplit(".", 1)[0] + ".")
    ]
if patch_milestones:
    release = patch_milestones[0]
    todo.append(f"<h3>0. Last items of {E(release)}</h3><ol>")
    todo_takeover[:] = [n for n in todo_takeover if rows[n].get("milestone") != release]
    todo.extend(
        (takeover_item if needs_takeover(n) else todo_item)(n)
        for n in sorted(
            (
                n
                for n, r in rows.items()
                if r.get("milestone") == release
                and n in V
                and (not waiting_on_author(n) or needs_takeover(n))
            ),
            key=priority,
        )
    )
    todo.append("</ol>")
todo_takeover[:] = [n for n in todo_takeover if n not in release_shown]
for title, items in (
    ("1. Merge", [n for n in lane_members("merge") if n not in release_shown]),
    ("1b. Take over (author silent)", todo_takeover),
    (
        "2. Review",
        [n for n in lane_members("review") if n not in release_shown][:TODO_REVIEW],
    ),
    ("3. Approve the run", todo_approve),
    (
        "4. Decide (crash or bug)",
        [n for n in lane_members("decide") if kind(n) <= 1],
    ),
):
    if not items:
        if items is todo_approve:
            todo.append(
                f'<h3>{title}</h3><p class="rubric">Nothing worth a run today: every held pull '
                "request is a false positive, false negative or enhancement with fewer than two "
                "reactions.</p>"
            )
        continue
    todo.append(f"<h3>{title}</h3><ol>")
    todo.extend(
        (takeover_item if items is todo_takeover else todo_item)(n) for n in items
    )
    todo.append("</ol>")
    if items is todo_approve:
        todo.append(
            f"<pre>{APPROVE_LOOP.format(numbers=' '.join(map(str, items)))}</pre>"
        )

# Astroid: the ranking and lanes of astroid_queue.py (which also renders
# astroid.html), so both pages always agree. Only the lanes needing you now
# are listed here, limited to the items worth your time.
ASTROID_FILE = HERE / "astroid_queue_data.json"
if ASTROID_FILE.exists():
    import astroid_queue

    ASTROID = astroid_queue.load_data()
    prs = sorted(ASTROID["prs"], key=astroid_queue.priority)

    def astroid_item(p: dict) -> str:
        category = astroid_queue.priority(p)[3]
        return (
            f'<li><a href="https://github.com/pylint-dev/astroid/pull/{p["n"]}">astroid #{p["n"]}</a> '
            f'<span class="k">{E(KIND_NAMES[category])}</span>{E(p["t"])} '
            f'<span class="do">— {TAKEOVER_ACTION if astroid_queue.needs_takeover(p) else astroid_queue.LANES[astroid_queue.lane(p)][3]}</span>'
            f'<span class="why">Why here: {E(astroid_queue.why(p))}</span>'
            "</li>"
        )

    todo.append(
        f'<h3>5. Astroid <span class="count">snapshot {E(ASTROID["snapshot"])}</span></h3>'
        '<p class="rubric">Same ranking. A fix in astroid reaches pylint users only after an astroid '
        "release and a bump of pylint's minimum astroid version, so a crash or bug fix there weighs as "
        "much as one in pylint. Contributor patches are listed when they are a crash, a bug, High "
        "priority or have two reactions; your own when they also carry a milestone. The full list is "
        'on the <a href="astroid.html">astroid queue</a>.</p>'
    )
    for key, title, limit, keep in (
        ("backport", "Backports", 8, lambda p: True),
        ("merge", "Merge", 8, lambda p: True),
        ("review", "Review (contributors, green)", 8, astroid_queue.worth),
        (
            "approve",
            "Approve the run",
            8,
            lambda p: astroid_queue.worth(p)
            and p["n"] not in astroid_queue.DO_NOT_APPROVE,
        ),
        (
            "ping",
            "Yours, waiting on a reviewer",
            10,
            lambda p: astroid_queue.worth(p) or bool(p["milestone"]),
        ),
        ("takeover", "Take over (author silent)", 8, astroid_queue.worth),
    ):
        if key == "takeover":
            items = [p for p in prs if astroid_queue.needs_takeover(p) and keep(p)][
                :limit
            ]
        else:
            items = [
                p
                for p in prs
                if astroid_queue.lane(p) == key
                and keep(p)
                and p["n"] not in release_astroid_shown
            ][:limit]
        if not items:
            continue
        todo.append(f"<h4>{title}</h4><ol>")
        todo.extend(astroid_item(p) for p in items)
        todo.append("</ol>")
        if key == "approve":
            numbers = " ".join(str(p["n"]) for p in items)
            todo.append(
                "<pre>"
                + APPROVE_LOOP.format(numbers=numbers).replace(
                    "pylint-dev/pylint", "pylint-dev/astroid"
                )
                + "</pre>"
            )
todo.append("</section>")

n_open = DATA["open_total"]
n_own = DATA["open_own"]
n_bot = sum(1 for r in rows.values() if r["a"].startswith("app/"))
counts = {lane: sum(1 for n in rows if lane_of(n) == lane) for lane in LANE_ORDER}
n_silent = sum(1 for n, r in rows.items() if n in V and r["lastcom"][0] == "-")
n_conflict = sum(1 for n, r in rows.items() if n in V and r["merge"] == "CONFLICTING")
total = sum(counts.values())
held = counts["approve"] + counts["retrigger"]

page = (
    (HERE / "pr_queue_template.html")
    .read_text()
    .format(
        n_open=n_open,
        n_own=n_own,
        n_bot=n_bot,
        total=total,
        held=held,
        counts=counts,
        n_silent=n_silent,
        n_conflict=n_conflict,
        snapshot=DATA["snapshot"],
        snapshot_long=__import__("datetime")
        .date.fromisoformat(DATA["snapshot"])
        .strftime("%-d %B %Y"),
        todo="".join(todo),
        body="".join(body),
    )
)
OUT.write_text(page)
print(f"wrote {OUT} — {total} PRs")
for lane in LANE_ORDER:
    print(f"  {lane:10s} {counts[lane]}")
