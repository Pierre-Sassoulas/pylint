# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Functional full-module tests for pylint."""

from pathlib import Path

import pytest

from pylint.testutils.functional_v2 import functional_tests

test_functional = pytest.mark.filterwarnings(
    # anomalous_backslash_escape and co. test strings Python warns about
    "ignore:invalid escape sequence"
)(functional_tests(Path(__file__).parent.resolve() / "functional"))
