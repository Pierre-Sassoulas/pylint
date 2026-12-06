# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Experimental: prove that one condition implies another with the z3 SMT solver.

Used by ``possibly-used-before-assignment`` to recognize that a name defined
under ``if <guard>:`` is safe to use under a later condition that implies
``<guard>``. Only active when ``z3-solver`` is installed.

The translation is conservative: any expression it does not understand becomes
an opaque boolean atom keyed by its source text. Losing information can only make
a proof fail (and the message stay), never make a wrong proof succeed, as long as
the names involved are not reassigned between the two conditions, which the
caller checks.
"""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from astroid import nodes

if TYPE_CHECKING:
    from collections.abc import Iterable

    import z3  # type: ignore[import-not-found]  # optional, not in mypy env
else:
    z3 = None  # pylint: disable=invalid-name  # bound by _load_z3()

# z3 takes ~100 ms to import: only check it is there, import it on first use.
Z3_AVAILABLE = importlib.util.find_spec("z3") is not None


def _load_z3() -> None:
    if globals()["z3"] is None:
        globals()["z3"] = importlib.import_module("z3")


_TIMEOUT_MS = 100
_COMPARISONS = {
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
}
_NEGATED_IDENTITY = {"is": False, "is not": True}


@dataclass
class _Translator:
    """Turn astroid condition nodes into z3 boolean formulas."""

    bools: dict[str, z3.BoolRef] = field(default_factory=dict)
    reals: dict[str, z3.ArithRef] = field(default_factory=dict)

    def _atom(self, key: str) -> z3.BoolRef:
        if key not in self.bools:
            self.bools[key] = z3.Bool(key)
        return self.bools[key]

    def _real(self, key: str) -> z3.ArithRef:
        # Real, not Int: ``x > 1 and x < 2`` is satisfiable for ``x = 1.5``.
        if key not in self.reals:
            self.reals[key] = z3.Real(key)
        return self.reals[key]

    def condition(self, node: nodes.NodeNG) -> z3.BoolRef:
        """Formula that is true when ``node`` is truthy."""
        match node:
            case nodes.BoolOp(op="and"):
                return z3.And(*(self.condition(v) for v in node.values))
            case nodes.BoolOp(op="or"):
                return z3.Or(*(self.condition(v) for v in node.values))
            case nodes.UnaryOp(op="not"):
                return z3.Not(self.condition(node.operand))
            case nodes.Const(value=bool() | int() | str() | None):
                return z3.BoolVal(bool(node.value))
            case nodes.NamedExpr():
                return self.condition(node.target)
            case nodes.AssignName():
                return self._atom(f"truthy({node.name})")
            case nodes.Compare():
                return self._compare(node)
        return self._atom(f"truthy({node.as_string()})")

    def _term(self, node: nodes.NodeNG) -> z3.ArithRef | None:
        """Numeric term for ``node``, or None if it is not number-like."""
        match node:
            case nodes.Const(value=bool()):
                return None
            case nodes.Const(value=int() | float()):
                return z3.RealVal(node.value)
            case nodes.UnaryOp(
                op="-", operand=nodes.Const(value=int() | float() as value)
            ) if not isinstance(value, bool):
                return z3.RealVal(-value)
            case nodes.Name() | nodes.Attribute():
                return self._real(f"num({node.as_string()})")
        return None

    def _compare(self, node: nodes.Compare) -> z3.BoolRef:
        """Chained comparison ``a < b <= c`` as a conjunction of pairs."""
        parts = []
        left = node.left
        for op, right in node.ops:
            parts.append(self._pair(left, op, right))
            left = right
        return z3.And(*parts) if len(parts) > 1 else parts[0]

    def _pair(self, left: nodes.NodeNG, op: str, right: nodes.NodeNG) -> z3.BoolRef:
        if op in _NEGATED_IDENTITY:
            for value, other in ((right, left), (left, right)):
                if isinstance(value, nodes.Const) and value.value is None:
                    is_none = self._atom(f"none({other.as_string()})")
                    return z3.Not(is_none) if _NEGATED_IDENTITY[op] else is_none
        if op in _COMPARISONS:
            left_term, right_term = self._term(left), self._term(right)
            # Only reason numerically when one side is an integer literal:
            # ``x < y`` between two names says nothing about their type.
            if (
                left_term is not None
                and right_term is not None
                and (isinstance(left, nodes.Const) or isinstance(right, nodes.Const))
            ):
                return _COMPARISONS[op](left_term, right_term)
        return self._atom(f"truthy({left.as_string()} {op} {right.as_string()})")


def implies(
    premises: Iterable[tuple[nodes.NodeNG, bool]],
    conclusions: Iterable[tuple[nodes.NodeNG, bool]],
) -> bool:
    """Return True if z3 proves that the premises imply the conclusions.

    Each item is ``(condition, polarity)``: the condition is known to be truthy
    when ``polarity`` is True, falsy otherwise.
    """
    _load_z3()
    translator = _Translator()

    def literal(node: nodes.NodeNG, polarity: bool) -> z3.BoolRef:
        formula = translator.condition(node)
        return formula if polarity else z3.Not(formula)

    premise = z3.And(*(literal(n, p) for n, p in premises))
    conclusion = z3.And(*(literal(n, p) for n, p in conclusions))
    solver = z3.Solver()
    solver.set("timeout", _TIMEOUT_MS)
    solver.add(premise, z3.Not(conclusion))
    return bool(solver.check() == z3.unsat)


def _use_site_premises(
    node: nodes.NodeNG, frame: nodes.LocalsDictNodeNG
) -> list[tuple[nodes.NodeNG, bool]]:
    """Conditions known to hold where ``node`` is evaluated, within ``frame``."""
    premises: list[tuple[nodes.NodeNG, bool]] = []
    child = node
    for parent in node.node_ancestors():
        if parent is frame:
            break
        match parent:
            case nodes.If() | nodes.IfExp():
                body = parent.body if isinstance(parent, nodes.If) else [parent.body]
                orelse = (
                    parent.orelse if isinstance(parent, nodes.If) else [parent.orelse]
                )
                if child in body:
                    premises.append((parent.test, True))
                elif child in orelse:
                    premises.append((parent.test, False))
            case nodes.BoolOp():
                # ``a and <child>``: ``a`` was truthy; ``a or <child>``: falsy.
                for value in parent.values[: parent.values.index(child)]:
                    premises.append((value, parent.op == "and"))
        child = parent
    return premises


def _definition_conditions(
    other_node: nodes.NodeNG, other_if: nodes.If
) -> list[tuple[nodes.NodeNG, bool]] | None:
    """Conditions under which ``other_node`` is certainly executed.

    None if a statement other than ``if`` (a loop, ``try``...) lies between
    ``other_node`` and ``other_if``, as the guard alone would not be enough.
    """
    conditions: list[tuple[nodes.NodeNG, bool]] = []
    child = other_node.statement()
    for parent in child.node_ancestors():
        if not isinstance(parent, nodes.If):
            return None
        if child in parent.body:
            conditions.append((parent.test, True))
        elif child in parent.orelse:
            conditions.append((parent.test, False))
        else:  # pragma: no cover  # a statement is in the body or the orelse
            return None
        if parent is other_if:
            return conditions
        child = parent
    return None  # pragma: no cover  # other_if is an ancestor


def _names_reassigned(
    tests: list[nodes.NodeNG], frame: nodes.LocalsDictNodeNG, start: int, end: int
) -> bool:
    """True if a name or attribute read in ``tests`` is (re)bound on a line in
    (start, end].
    """
    names: set[str] = set()
    attributes: set[str] = set()
    for test in tests:
        names.update(n.name for n in test.nodes_of_class(nodes.Name))
        names.update(n.name for n in test.nodes_of_class(nodes.AssignName))
        attributes.update(n.as_string() for n in test.nodes_of_class(nodes.Attribute))
    if any(
        start < assign.lineno <= end
        for name in names
        for assign in frame.locals.get(name, ())
    ):
        return True
    return any(
        start < assign.lineno <= end and assign.as_string() in attributes
        for assign in frame.nodes_of_class(nodes.AssignAttr)
    )


def node_guarded_by_implied_condition(
    node: nodes.NodeNG, other_if: nodes.If, other_node: nodes.NodeNG
) -> bool:
    """Return True if every path reaching ``node`` also executed ``other_node``.

    That is: the conditions known to hold at ``node`` imply the conditions under
    which ``other_if`` executes ``other_node``, and no name in those conditions
    changes in between.
    """
    if not Z3_AVAILABLE:  # pragma: no cover
        return False
    frame = node.frame()
    if other_if.frame() is not frame or node.lineno <= other_if.lineno:
        return False
    conclusions = _definition_conditions(other_node, other_if)
    if conclusions is None:
        return False
    premises = _use_site_premises(node, frame)
    if not premises:
        return False
    tests = [test for test, _ in (*premises, *conclusions)]
    # A call can return something different each time: never assume two
    # identical calls agree.
    if any(next(test.nodes_of_class(nodes.Call), None) for test in tests):
        return False
    start = min(test.lineno for test in tests)
    if _names_reassigned(tests, frame, start, node.lineno):
        return False
    return implies(premises, conclusions)
