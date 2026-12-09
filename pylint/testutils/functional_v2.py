# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Functional tests for pylint and its plugins, checked with pytest-remaster.

A functional test is a ``foo.py`` file with, next to it:

- ``foo.txt``: every message pylint emits on ``foo.py``, the golden master.
- ``# [symbol]`` annotations in ``foo.py``, on the lines that get a message.
  They are a readable view of ``foo.txt``, checked and rewritten the same way.
- ``foo.rc``, optional: pylint options, and a ``[testoptions]`` section.

``pytest --remaster`` rewrites both the ``.txt`` and the annotations.
"""

from __future__ import annotations

import configparser
import csv
import difflib
import importlib.util
import io
import platform
import re
import sys
import tokenize
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, fields
from fnmatch import fnmatch
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from pylint import checkers
from pylint.config.config_initialization import _config_initialization
from pylint.lint import PyLinter
from pylint.lint.pylinter import MANAGER
from pylint.testutils.constants import _EXPECTED_RE, _OPERATORS
from pylint.testutils.functional.find_functional_tests import (
    _check_functional_tests_structure,
)
from pylint.testutils.reporter_for_tests import FunctionalTestReporter

if TYPE_CHECKING:
    from pytest_remaster import GoldenMaster

    from pylint.message import Message

PYLINTRC = Path(__file__).parent / "testing_pylintrc"
CURRENT = sys.version_info[:2]
MAX_LINE_LENGTH = 100  # pylint's default, which the tests keep


def functional_tests(
    directory: Path, *, args: Sequence[str] = (), exclude: Sequence[str] = ()
) -> Callable[..., None]:
    """Return a pytest test parametrized over the functional tests in *directory*.

    Assign it to a ``test_*`` name in a test module::

        test_functional = functional_tests(
            Path(__file__).parent / "functional", args=["--load-plugins=my_plugin"]
        )

    *args* are pylint command line arguments given to every test, *exclude* glob
    patterns relative to *directory*, like ``"migrations/*"``.
    """
    directory = Path(directory)
    _check_functional_tests_structure(directory, max_file_per_directory=40)
    paths = [
        path
        for path in _python_files(directory)
        if not any(fnmatch(path.relative_to(directory).as_posix(), p) for p in exclude)
    ]

    def test_functional(
        path: Path,
        golden_master: GoldenMaster,
        remaster: bool,
        pytestconfig: pytest.Config,
    ) -> None:
        __tracebackhide__ = True  # pylint: disable=unused-variable
        minimal = pytestconfig.getoption("minimal_messages_config", default=False)
        check_functional(
            path, golden_master, remaster=remaster, minimal=minimal, args=args
        )

    parametrize = pytest.mark.parametrize("path", paths, ids=[p.stem for p in paths])
    return parametrize(test_functional)  # type: ignore[no-any-return]


def check_functional(
    path: Path,
    golden_master: GoldenMaster,
    *,
    remaster: bool,
    minimal: bool = False,
    args: Sequence[str] = (),
) -> None:
    """Lint *path*, then check its ``.txt`` and its annotations.

    Pass the ``golden_master`` and ``remaster`` fixtures of pytest-remaster.
    """
    __tracebackhide__ = True  # pylint: disable=unused-variable
    options = _TestOptions.read(path.with_suffix(".rc"))
    if reason := options.skip_reason(minimal):
        pytest.skip(reason)
    expected, override = _expected_output(path)
    compared = override if override and override.exists() else expected
    args = [*args, *_minimal_args(compared)] if minimal else [*args]
    rewritten = ""
    # An annotation can change the output, like the length of a too long line:
    # after rewriting the annotations, lint again so the .txt matches them.
    for _ in range(2):
        errors: list[str] = []
        try:
            messages = _lint(path, args)
        finally:
            MANAGER.brain["module_denylist"] = set()
            MANAGER.brain["prefer_stubs"] = False
        end_position = CURRENT >= options.min_pyver_end_position
        output = _serialize(messages, end_position=end_position)
        written = override or expected
        if not output and remaster and written.suffixes[0][1:].isdigit():
            # pytest-remaster deletes the file of an empty output, but an empty
            # version file must stay: without it this version reads an older one.
            if not written.exists() or written.stat().st_size:
                written.write_text("", encoding="utf-8")
                errors.append(f"Emptied {written}, review it with git diff.")
        try:
            golden_master.check(output, expected, override_path=override)
        except pytest.fail.Exception as exc:
            errors.append(str(exc))
        error = _check_annotations(path, messages, remaster=remaster)
        if not (remaster and error):
            break
        rewritten = error
    if error := error or rewritten:
        errors.append(error)
    if errors:
        pytest.fail("\n\n".join(errors), pytrace=False)


def _check_annotations(path: Path, messages: list[Message], *, remaster: bool) -> str:
    """Compare the annotations of *path* with *messages*, or rewrite them.

    Not a ``golden_master.check``: the source is compared and written byte for
    byte, since its line endings and final newline are part of the test.
    """
    __tracebackhide__ = True  # pylint: disable=unused-variable
    raw = path.read_bytes()
    try:
        encoding = tokenize.detect_encoding(io.BytesIO(raw).readline)[0]
    except SyntaxError:  # An invalid encoding declaration, tested on purpose
        encoding = "utf-8"
    # surrogateescape keeps invalid bytes as they are when the file is rewritten
    source = raw.decode(encoding, "surrogateescape")
    annotated = _annotate(source, messages)
    if annotated == source:
        return ""
    if remaster:
        path.write_bytes(annotated.encode(encoding, "surrogateescape"))
        return f"Annotations rewritten in {path}, review them with git diff."
    diff = difflib.unified_diff(
        source.splitlines(), annotated.splitlines(), str(path), "actual", lineterm=""
    )
    return (
        "Wrong annotations:\n"
        + "\n".join(diff)
        + f"\nRun with --remaster to fix {path}."
    )


# --- Discovery and options ---------------------------------------------------


def _python_files(directory: Path) -> Iterator[Path]:
    for path in sorted(directory.rglob("*.py")):
        if path.name != "__init__.py" and "__pycache__" not in path.parts:
            yield path


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


@dataclass
class _TestOptions:
    """The ``[testoptions]`` section of a test's ``.rc`` file."""

    min_pyver: tuple[int, ...] = (2, 5)
    max_pyver: tuple[int, ...] = (4, 0)
    min_pyver_end_position: tuple[int, ...] = (3, 8)
    requires: tuple[str, ...] = ()
    except_implementations: tuple[str, ...] = ()
    exclude_platforms: tuple[str, ...] = ()
    exclude_from_minimal_messages_config: bool = False

    @classmethod
    def read(cls, rc_file: Path) -> _TestOptions:
        parser = configparser.ConfigParser()
        parser.read(rc_file, encoding="utf-8")
        options = cls()
        if not parser.has_section("testoptions"):
            return options
        for name, value in parser["testoptions"].items():
            default = getattr(options, name, None)
            assert default is not None, f"{rc_file}: unknown [testoptions] {name!r}"
            if isinstance(default, bool):
                setattr(options, name, parser.getboolean("testoptions", name))
            elif name.endswith(("_pyver", "_position")):
                setattr(options, name, _version(value))
            else:
                setattr(options, name, tuple(i.strip() for i in value.split(",")))
        return options

    def skip_reason(self, minimal: bool) -> str:
        if not self.min_pyver <= sys.version_info < self.max_pyver:
            return f"Test cannot run with Python {platform.python_version()}."
        if missing := [r for r in self.requires if importlib.util.find_spec(r) is None]:
            return f"Requires {','.join(missing)} to be present."
        if platform.python_implementation() in self.except_implementations:
            return f"Test cannot run with {platform.python_implementation()}."
        if sys.platform.lower() in self.exclude_platforms:
            return f"Test cannot run on platform {sys.platform!r}."
        if minimal and self.exclude_from_minimal_messages_config:
            return "Test excluded from --minimal-messages-config."
        return ""


def _expected_output(path: Path) -> tuple[Path, Path | None]:
    """Return the expected output to compare with, and where a new one goes.

    ``foo.312.txt`` is the output of Python 3.12 and later, until a more recent
    version file. When the file found was written for an older version, a
    different output is recorded in this version's own file, and the older one
    is never rewritten.
    """
    versions = sorted(
        (int(digits[0]), int(digits[1:]))
        for file in path.parent.glob(f"{path.stem}.[0-9]*.txt")
        if (digits := file.suffixes[0][1:]).isdigit()
    )
    found = [v for v in versions if v <= CURRENT]
    implementation = platform.python_implementation().lower()
    override = None
    if found:
        base = path.with_suffix(f".{found[-1][0]}{found[-1][1]}.txt")
        if found[-1] != CURRENT:
            override = path.with_suffix(f".{CURRENT[0]}{CURRENT[1]}.txt")
    else:
        base = path.with_suffix(".txt")
    if implementation != "cpython":
        specific = base.with_suffix(f".{implementation}.txt")
        if specific.exists():
            return specific, None
    return base, override


def _minimal_args(expected: Path) -> list[str]:
    symbols = {"astroid-error", "fatal", "syntax-error"}
    if expected.exists():
        with expected.open(encoding="utf-8") as stream:
            symbols.update(row[0] for row in csv.reader(stream, delimiter=":") if row)
    return ["--disable=all", f"--enable={','.join(sorted(symbols))}"]


# --- Linting and serializing -------------------------------------------------


def _lint(path: Path, args: Sequence[str]) -> list[Message]:
    # A module inferred before is cached, and inferring it again can differ
    for name, module in list(MANAGER.astroid_cache.items()):
        if module.file == str(path):
            del MANAGER.astroid_cache[name]
    linter = PyLinter()
    linter.config.persistent = 0
    checkers.initialize(linter)
    for field in fields(_TestOptions):  # They are in the .rc file too
        linter._arg_parser.add_argument(f"--{field.name}")
    plugins = [a.split("=", 1)[1] for a in args if a.startswith("--load-plugins=")]
    for plugin_list in plugins:
        linter.load_plugin_modules(p.strip() for p in plugin_list.split(","))
    rc_file = path.with_suffix(".rc")
    if rc_file.exists():
        for symbol in ("suppressed-message", "locally-disabled", "useless-suppression"):
            linter.disable(symbol)
    reporter = FunctionalTestReporter()
    rest = [a for a in args if not a.startswith("--load-plugins=")]
    _config_initialization(
        linter,
        args_list=[str(path), *rest],
        config_file=rc_file if rc_file.exists() else PYLINTRC,
        reporter=reporter,
    )
    linter.check([str(path)])
    messages: list[Message] = reporter.messages
    for message in messages:
        assert message.symbol != "fatal", f"Pylint analysis failed: {message.msg}"
    return sorted(messages, key=lambda m: (m.line, m.symbol, m.msg))


def _serialize(messages: list[Message], *, end_position: bool) -> str:
    stream = io.StringIO()
    writer = csv.writer(stream, delimiter=":", lineterminator="\n")
    for m in messages:
        writer.writerow(
            str(field)
            for field in (
                m.symbol,
                m.line,
                m.column,
                m.end_line if end_position else None,
                m.end_column if end_position else None,
                m.obj or "",
                m.msg.replace("\r\n", "\n"),
                m.confidence.name,
            )
        )
    return stream.getvalue().rstrip("\n")


# --- Annotations ---------------------------------------------------------------


@dataclass
class _Annotation:
    line: int  # 0-based index of the line holding the comment
    target: int  # 1-based line the messages are about
    offset: str | None  # as written: "+1", "-2", "12" or None
    condition: str | None  # as written: ">=3.12" or None
    symbols: list[str]
    start: int
    end: int
    applies: bool = True  # False when written for another Python version
    changed: bool = False

    def render(self) -> str:
        prefix = "".join(f"{part}: " for part in (self.offset, self.condition) if part)
        return f"  # {prefix}[{', '.join(self.symbols)}]"


def _annotations(lines: list[str]) -> list[_Annotation]:
    found = []
    for index, line in enumerate(lines):
        for match in _EXPECTED_RE.finditer(line):
            offset = match["line"]
            if offset is None:
                target = index + 1
            elif offset[0] in "+-":
                target = index + 1 + int(offset)
            else:
                target = int(offset)
            condition, applies = None, True
            if match["version"]:
                condition = f"{match['op']}{match['version']}"
                applies = _OPERATORS[match["op"]](
                    sys.version_info, _version(match["version"])
                )
            symbols = [s.strip() for s in match["msgs"].split(",")]
            found.append(
                _Annotation(
                    index,
                    target,
                    offset,
                    condition,
                    symbols,
                    match.start(),
                    match.end(),
                    applies,
                )
            )
    return found


def _hosts(source: str, lines: list[str]) -> set[int]:
    """Return the 1-based lines where an annotation can be added.

    The line must end with code: inside a string or a backslash continuation a
    comment is impossible, and on a blank line, after a comment or after
    trailing whitespace, the annotation would change what the test checks.
    """
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, SyntaxError):  # A syntax error test
        ends = {
            n for n, line in enumerate(lines, 1) if not line.rstrip().endswith("\\")
        }
        comments = {n for n, line in enumerate(lines, 1) if "#" in line}
    else:
        ends = {t.start[0] for t in tokens if t.type in {tokenize.NEWLINE, tokenize.NL}}
        comments = {t.start[0] for t in tokens if t.type == tokenize.COMMENT}
    return {
        number
        for number in ends - comments
        if number <= len(lines)
        and (body := lines[number - 1].rstrip("\r\n")).strip()
        and body == body.rstrip()
    }


def _annotate(source: str, messages: list[Message]) -> str:
    """Return *source* with the annotations matching *messages*.

    Annotations that apply to this interpreter are fixed in place: a symbol that
    is no longer emitted is removed, a new one is added to an annotation of its
    line, or to a new ``# [symbol]`` comment. Annotations for another Python
    version are left as they are. The source is returned unchanged when the
    annotations already match.
    """
    lines = re.findall(r"[^\n]*\n|[^\n]+$", source)
    if not lines:  # An annotation would make the file no longer empty
        return source
    annotations = [a for a in _annotations(lines) if a.applies]
    expected: dict[int, Counter[str]] = defaultdict(Counter)
    for annotation in annotations:
        expected[annotation.target].update(annotation.symbols)
    actual: dict[int, Counter[str]] = defaultdict(Counter)
    for message in messages:
        actual[message.line].update([message.symbol])
    changed = {t for t in expected.keys() | actual.keys() if expected[t] != actual[t]}
    if not changed:
        return source
    hosts = _hosts(source, lines)
    width = {n: len(line.rstrip("\r\n")) for n, line in enumerate(lines, 1)}
    new: list[_Annotation] = []
    for target in sorted(changed):
        missing = expected[target] - actual[target]
        extra = sorted((actual[target] - expected[target]).elements())
        own = [a for a in annotations if a.target == target]
        for annotation in own:
            for symbol in list(annotation.symbols):
                if missing[symbol]:
                    missing[symbol] -= 1
                    annotation.symbols.remove(symbol)
                    annotation.changed = True
        if not extra:
            continue
        if own:
            host = next((a for a in own if a.condition), own[0])
            added = sum(len(symbol) + 2 for symbol in extra)
            if width[host.line + 1] + added <= MAX_LINE_LENGTH:
                host.symbols.extend(extra)
                host.changed = True
                width[host.line + 1] += added
                continue
        new.extend(_place(target, extra, hosts, width))
    return _render(lines, annotations, new)


def _place(
    target: int, symbols: list[str], hosts: set[int], width: dict[int, int]
) -> list[_Annotation]:
    """Annotate *target* on itself, or on the nearest line above, or below.

    A line that the annotation would make too long is skipped, since the
    annotation would add a line-too-long message of its own. When no line can
    take all the symbols, each symbol is placed on its own.
    """
    candidates = sorted(hosts, key=lambda line: (line > target, abs(line - target)))
    if annotation := _fitting(target, symbols, candidates, width):
        return [annotation]
    placed = []
    for symbol in symbols:
        annotation = _fitting(target, [symbol], candidates, width)
        if annotation is None:  # Fits nowhere: the nearest line, even too long
            host = candidates[0] if candidates else max(target, 1)
            offset = _offset(target, host)
            annotation = _Annotation(host - 1, target, offset, None, [symbol], -1, -1)
        placed.append(annotation)
    return placed


def _fitting(
    target: int, symbols: list[str], candidates: list[int], width: dict[int, int]
) -> _Annotation | None:
    for host in candidates:
        annotation = _Annotation(
            host - 1, target, _offset(target, host), None, symbols, -1, -1
        )
        if width[host] + len(annotation.render()) <= MAX_LINE_LENGTH:
            width[host] += len(annotation.render())
            return annotation
    return None


def _offset(target: int, host: int) -> str | None:
    if target < 1:  # A message about line 0
        return str(target)
    return None if host == target else f"{target - host:+d}"


def _render(
    lines: list[str], annotations: list[_Annotation], new: list[_Annotation]
) -> str:
    edits: dict[int, list[tuple[int, int, str]]] = defaultdict(list)
    for annotation in (a for a in annotations if a.changed):
        text = annotation.render() if annotation.symbols else ""
        if not text and lines[annotation.line][annotation.end :].strip():
            text = "  #"  # Keep the rest of the comment a comment
        edits[annotation.line].append((annotation.start, annotation.end, text))
    for annotation in new:
        edits[annotation.line].append((-1, -1, annotation.render()))
    result = []
    for index, line in enumerate(lines):
        if index not in edits:
            result.append(line)
            continue
        body = line.rstrip("\r\n")
        ending = line[len(body) :]
        appended = "".join(text for start, _, text in edits[index] if start < 0)
        for start, end, text in sorted(edits[index], reverse=True):
            if start >= 0:
                body = body[:start] + text + body[end:]
        result.append(body + appended + ending)
    return "".join(result)
