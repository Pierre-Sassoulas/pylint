# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Tests for the functional test harness built on pytest-remaster."""

from __future__ import annotations

import platform
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pytest_remaster import GoldenMaster

from pylint.testutils import functional_v2
from pylint.testutils.functional_v2 import (
    _annotate,
    _expected_output,
    _TestOptions,
    check_functional,
    functional_tests,
)

CURRENT = f"{sys.version_info[0]}{sys.version_info[1]}"


def _messages(*pairs: tuple[int, str]) -> list[Any]:
    return [SimpleNamespace(line=line, symbol=symbol) for line, symbol in pairs]


# --- _annotate -----------------------------------------------------------------


def test_annotate_returns_the_source_when_it_matches() -> None:
    source = "apple = 1\r\nbanana = 2  #[invalid-name]\r\n"
    assert _annotate(source, _messages((2, "invalid-name"))) is source


def test_annotate_moves_a_symbol_and_leaves_the_rest_as_written() -> None:
    source = "apple = 1\nbanana = 2  #[invalid-name]\ncherry = 3 # [unused-variable]\n"
    messages = _messages((1, "invalid-name"), (3, "unused-variable"))
    assert _annotate(source, messages) == (
        "apple = 1  # [invalid-name]\nbanana = 2\ncherry = 3 # [unused-variable]\n"
    )


def test_annotate_adds_to_an_annotation_of_the_line() -> None:
    source = "apple = 1  # [invalid-name]\n"
    messages = _messages((1, "invalid-name"), (1, "blacklisted-name"))
    assert _annotate(source, messages) == (
        "apple = 1  # [invalid-name, blacklisted-name]\n"
    )


def test_annotate_counts_repeated_symbols() -> None:
    source = "apple(1, 2)  # [too-many-function-args]\n"
    messages = _messages(*[(1, "too-many-function-args")] * 2)
    assert _annotate(source, messages) == (
        "apple(1, 2)  # [too-many-function-args, too-many-function-args]\n"
    )


def test_annotate_inside_a_string_goes_on_the_nearest_line_above() -> None:
    source = 'apple = 1\nBANANA = """\nyellow\n"""\n'
    assert _annotate(source, _messages((3, "line-too-long"))) == (
        'apple = 1  # +2: [line-too-long]\nBANANA = """\nyellow\n"""\n'
    )


def test_annotate_inside_the_first_string_goes_below() -> None:
    source = '"""\nA fruit basket\n"""\nAPPLE = 1\n'
    assert _annotate(source, _messages((2, "line-too-long"))) == (
        '"""\nA fruit basket\n"""  # -1: [line-too-long]\nAPPLE = 1\n'
    )


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("x = 1  #", id="comment"),
        pytest.param("x = 1   ", id="trailing-whitespace"),
        pytest.param("", id="blank"),
    ],
)
def test_annotate_never_changes_the_line_it_is_about(line: str) -> None:
    source = f"apple = 1\n{line}\n"
    assert _annotate(source, _messages((2, "cat"))) == (
        f"apple = 1  # +1: [cat]\n{line}\n"
    )


def test_annotate_never_makes_a_line_too_long() -> None:
    long_line = "APPLE = " + "1 + " * 22 + "1"
    source = f"BANANA = 1\n{long_line}\n"
    messages = _messages((2, "line-too-long"))
    assert _annotate(source, messages) == (
        f"BANANA = 1  # +1: [line-too-long]\n{long_line}\n"
    )


def test_annotate_splits_symbols_that_do_not_fit_together() -> None:
    symbols = ["too-many-arguments", "too-many-branches", "too-many-locals"]
    source = f"BANANA = '{'b' * 38}'\n" * 4 + f"def {'f' * 50}(): ...\n"
    messages = _messages(*[(5, symbol) for symbol in symbols])
    annotated = _annotate(source, messages)
    assert "# [too-many-arguments]" in annotated
    assert "# +1: [too-many-branches]" in annotated
    assert "# +2: [too-many-locals]" in annotated
    assert _annotate(annotated, messages) is annotated


def test_annotate_keeps_the_annotations_of_other_python_versions() -> None:
    source = "apple = 1  # <3.0: [old] # >=3.0: [new]\n"
    assert _annotate(source, _messages()) == "apple = 1  # <3.0: [old]\n"


def test_annotate_keeps_the_text_after_a_removed_annotation() -> None:
    source = "apple = 1  # [cat] FALSE NEGATIVE\n"
    assert _annotate(source, _messages()) == "apple = 1  # FALSE NEGATIVE\n"


def test_annotate_a_message_about_line_zero() -> None:
    assert _annotate("apple = 1\n", _messages((0, "cat"))) == (
        "apple = 1  # 0: [cat]\n"
    )


def test_annotate_never_fills_an_empty_file() -> None:
    assert _annotate("", _messages((1, "empty-file"))) == ""


def test_annotate_a_syntax_error() -> None:
    source = "apple = (\\\nbanana = 2\n"
    assert _annotate(source, _messages((1, "syntax-error"))) == (
        "apple = (\\\nbanana = 2  # -1: [syntax-error]\n"
    )


# --- Expected output files -----------------------------------------------------


def test_expected_output_without_version_file(tmp_path: Path) -> None:
    assert _expected_output(tmp_path / "apple.py") == (tmp_path / "apple.txt", None)


def test_expected_output_of_an_older_version_is_never_rewritten(
    tmp_path: Path,
) -> None:
    (tmp_path / "apple.30.txt").touch()
    assert _expected_output(tmp_path / "apple.py") == (
        tmp_path / "apple.30.txt",
        tmp_path / f"apple.{CURRENT}.txt",
    )


def test_expected_output_of_this_version(tmp_path: Path) -> None:
    (tmp_path / "apple.30.txt").touch()
    (tmp_path / f"apple.{CURRENT}.txt").touch()
    (tmp_path / "apple.400.txt").touch()
    assert _expected_output(tmp_path / "apple.py") == (
        tmp_path / f"apple.{CURRENT}.txt",
        None,
    )


def test_expected_output_of_another_implementation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(platform, "python_implementation", lambda: "PyPy")
    assert _expected_output(tmp_path / "apple.py") == (tmp_path / "apple.txt", None)
    (tmp_path / "apple.pypy.txt").touch()
    assert _expected_output(tmp_path / "apple.py") == (
        tmp_path / "apple.pypy.txt",
        None,
    )


# --- Test options --------------------------------------------------------------


def test_options_without_rc_file(tmp_path: Path) -> None:
    options = _TestOptions.read(tmp_path / "apple.rc")
    assert options == _TestOptions()
    assert not options.skip_reason(minimal=True)


def test_options_from_rc_file(tmp_path: Path) -> None:
    rc_file = tmp_path / "apple.rc"
    rc_file.write_text(
        "[MAIN]\nload-plugins=banana\n[testoptions]\nmin_pyver=3.10\n"
        "requires=os, no_such_fruit\nexclude_from_minimal_messages_config=yes\n",
        encoding="utf-8",
    )
    options = _TestOptions.read(rc_file)
    assert options.min_pyver == (3, 10)
    assert options.requires == ("os", "no_such_fruit")
    assert options.exclude_from_minimal_messages_config
    assert options.skip_reason(minimal=False) == "Requires no_such_fruit to be present."


@pytest.mark.parametrize(
    "options, reason",
    [
        (_TestOptions(min_pyver=(4, 0)), "Test cannot run with Python"),
        (_TestOptions(max_pyver=(3, 0)), "Test cannot run with Python"),
        (_TestOptions(except_implementations=("CPython", "PyPy")), "cannot run with"),
        (_TestOptions(exclude_platforms=(sys.platform,)), "cannot run on platform"),
        (_TestOptions(exclude_from_minimal_messages_config=True), "excluded from"),
    ],
)
def test_options_skip_reason(options: _TestOptions, reason: str) -> None:
    assert reason in options.skip_reason(minimal=True)


def test_options_unknown(tmp_path: Path) -> None:
    rc_file = tmp_path / "apple.rc"
    rc_file.write_text("[testoptions]\nbanana=1\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="unknown"):
        _TestOptions.read(rc_file)


# --- check_functional ------------------------------------------------------------

FRUIT = '"""Fruits."""\n\n\ndef Apple():\n    """An apple."""\n'
OUTPUT = (
    "invalid-name:4:0:4:9:Apple:"
    '"Function name ""Apple"" doesn\'t conform to snake_case naming style":HIGH\n'
)


def _check(path: Path, remaster: bool, **kwargs: Any) -> None:
    golden_master = GoldenMaster(remaster=remaster)
    try:
        check_functional(path, golden_master, remaster=remaster, **kwargs)
    finally:
        golden_master._updated.clear()  # Checked through the files instead


def test_check_functional_strict(tmp_path: Path) -> None:
    path = tmp_path / "apple.py"
    path.write_text(FRUIT, encoding="utf-8")
    with pytest.raises(pytest.fail.Exception) as raised:
        _check(path, remaster=False)
    assert "apple.txt does not exist" in str(raised.value)
    assert "+def Apple():  # [invalid-name]" in str(raised.value)
    assert path.read_text(encoding="utf-8") == FRUIT


def test_check_functional_remaster_fixes_both_in_one_run(tmp_path: Path) -> None:
    path = tmp_path / "avocado.py"
    path.write_text(FRUIT, encoding="utf-8")
    with pytest.raises(pytest.fail.Exception, match="Annotations rewritten"):
        _check(path, remaster=True)
    assert "def Apple():  # [invalid-name]\n" in path.read_text(encoding="utf-8")
    assert (tmp_path / "avocado.txt").read_text(encoding="utf-8") == OUTPUT
    _check(path, remaster=False)


def test_check_functional_keeps_the_bytes_of_the_source(tmp_path: Path) -> None:
    path = tmp_path / "apple.py"
    source = b"# -*- coding: latin-1 -*-\r\n'''\xe9t\xe9'''\r\nx = 1"
    path.write_bytes(source)
    with pytest.raises(pytest.fail.Exception):
        _check(path, remaster=True)
    assert path.read_bytes() == (
        b"# -*- coding: latin-1 -*-\r\n'''\xe9t\xe9'''  # -1: [bad-file-encoding]\r\n"
        b"x = 1  # [invalid-name, missing-final-newline]"
    )


def test_check_functional_keeps_an_empty_version_file(tmp_path: Path) -> None:
    path = tmp_path / "apple.py"
    path.write_text('"""Fruits."""\n', encoding="utf-8")
    (tmp_path / "apple.30.txt").write_text(OUTPUT, encoding="utf-8")
    with pytest.raises(pytest.fail.Exception, match="Emptied"):
        _check(path, remaster=True)
    assert (tmp_path / f"apple.{CURRENT}.txt").read_text(encoding="utf-8") == ""
    assert (tmp_path / "apple.30.txt").read_text(encoding="utf-8") == OUTPUT
    _check(path, remaster=True)


def test_check_functional_skips(tmp_path: Path) -> None:
    path = tmp_path / "apple.py"
    path.write_text(FRUIT, encoding="utf-8")
    path.with_suffix(".rc").write_text("[testoptions]\nmin_pyver=4.0\n", "utf-8")
    with pytest.raises(pytest.skip.Exception):
        _check(path, remaster=False)


def test_check_functional_minimal_messages_and_plugin(tmp_path: Path) -> None:
    path = tmp_path / "apple.py"
    path.write_text(FRUIT.replace("def Apple", "def apple"), encoding="utf-8")
    (tmp_path / "apple.txt").write_text("", encoding="utf-8")
    args = ["--load-plugins=pylint.extensions.docparams"]
    _check(path, remaster=False, minimal=True, args=args)


def test_functional_tests_parametrizes_the_files(tmp_path: Path) -> None:
    for name in ("a/apple.py", "a/avocado.py", "a/__init__.py", "b/banana.py"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).touch()
    test = functional_tests(tmp_path, exclude=["b/*"])
    (mark,) = test.pytestmark  # type: ignore[attr-defined]
    assert [p.name for p in mark.args[1]] == ["apple.py", "avocado.py"]
    assert mark.kwargs["ids"] == ["apple", "avocado"]


def test_annotate_with_an_absolute_line() -> None:
    source = "apple = 1  # 2: [cat]\nbanana = 2\n"
    assert _annotate(source, _messages((2, "cat"))) is source


def test_annotate_a_full_line_gets_a_new_annotation() -> None:
    long_line = "APPLE = " + "1 + " * 20 + "1  # [cat]"
    source = f"BANANA = 1\n{long_line}\n"
    assert _annotate(source, _messages((2, "cat"), (2, "dog"))) == (
        f"BANANA = 1  # +1: [dog]\n{long_line}\n"
    )


def test_annotate_a_symbol_too_long_for_any_line() -> None:
    symbol = "a" * 100
    assert _annotate("apple = 1\n", _messages((1, symbol))) == (
        f"apple = 1  # [{symbol}]\n"
    )


def test_check_functional_with_an_invalid_encoding(tmp_path: Path) -> None:
    path = tmp_path / "apple.py"
    path.write_bytes(b"# -*- coding: no-such-fruit -*-\nAPPLE = 1\n")
    with pytest.raises(pytest.fail.Exception, match="Annotations rewritten"):
        _check(path, remaster=True)
    assert b"APPLE = 1  # -1: [syntax-error]\n" in path.read_bytes()


def test_check_functional_with_rc_file(tmp_path: Path) -> None:
    path = tmp_path / "apple.py"
    path.write_text(FRUIT, encoding="utf-8")
    path.with_suffix(".rc").write_text("[BASIC]\nfunction-rgx=[A-Z]+[a-z]*\n", "utf-8")
    _check(path, remaster=False)


def test_check_functional_gives_up_on_annotations_that_keep_changing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "apple.py"
    path.write_text(FRUIT.replace("def Apple", "def apple"), encoding="utf-8")
    monkeypatch.setattr(
        functional_v2, "_check_annotations", lambda *_, **__: "Annotations moved"
    )
    with pytest.raises(pytest.fail.Exception, match="Annotations moved"):
        _check(path, remaster=True)


def test_functional_tests_runs_check_functional(tmp_path: Path) -> None:
    directory = tmp_path / "a"
    directory.mkdir()
    path = directory / "apple.py"
    path.write_text(FRUIT.replace("def Apple", "def apple"), encoding="utf-8")
    config = SimpleNamespace(getoption=lambda name, default: True)
    test = functional_tests(tmp_path)
    test(path, GoldenMaster(remaster=False), remaster=False, pytestconfig=config)
