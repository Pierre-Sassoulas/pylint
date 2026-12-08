# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Checker for anything related to the async protocol (PEP 492)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import astroid
import astroid.bases
import astroid.exceptions
from astroid import nodes

from pylint import checkers
from pylint.checkers import utils as checker_utils
from pylint.checkers.utils import decorated_with

if TYPE_CHECKING:
    from pylint.lint import PyLinter


class AsyncChecker(checkers.BaseChecker):
    name = "async"
    msgs = {
        "E1700": (
            "Yield inside async function",
            "yield-inside-async-function",
            "Used when an `yield` or `yield from` statement is "
            "found inside an async function.",
            {"minversion": (3, 5)},
        ),
        "E1701": (
            "Async context manager '%s' doesn't implement __aenter__ and __aexit__.",
            "not-async-context-manager",
            "Used when an async context manager is used with an object "
            "that does not implement the async context management protocol.",
            {"minversion": (3, 5)},
        ),
    }

    def open(self) -> None:
        self._mixin_class_rgx = self.linter.config.mixin_class_rgx
        self._async_generators = ["contextlib.asynccontextmanager"]

    @checker_utils.only_required_for_messages("yield-inside-async-function")
    def visit_asyncfunctiondef(self, node: nodes.AsyncFunctionDef) -> None:
        for child in node.nodes_of_class(nodes.Yield):
            if child.scope() is node and isinstance(child, nodes.YieldFrom):
                self.add_message("yield-inside-async-function", node=child)

    @checker_utils.only_required_for_messages("not-async-context-manager")
    def visit_asyncwith(self, node: nodes.AsyncWith) -> None:
        for ctx_mgr, _ in node.items:
            match inferred := checker_utils.safe_infer(ctx_mgr):
                case _ if not inferred:
                    continue
                case nodes.AsyncFunctionDef():
                    # Check if we are dealing with a function decorated
                    # with contextlib.asynccontextmanager.
                    if decorated_with(inferred, self._async_generators):
                        continue
                    inferred_name = inferred.name
                case astroid.bases.AsyncGenerator():
                    # Check if we are dealing with a function decorated
                    # with contextlib.asynccontextmanager.
                    if decorated_with(inferred.parent, self._async_generators):
                        continue
                    inferred_name = inferred.name
                case _:
                    inferred_name = checker_utils.missing_context_manager_methods(
                        inferred,
                        ("__aenter__", "__aexit__"),
                        ignore_mixins="not-async-context-manager"
                        in self.linter.config.ignored_checks_for_mixins,
                        mixin_class_rgx=self._mixin_class_rgx,
                    )
                    if inferred_name is None:
                        continue
            self.add_message(
                "not-async-context-manager", node=node, args=(inferred_name,)
            )


def register(linter: PyLinter) -> None:
    linter.register_checker(AsyncChecker(linter))
