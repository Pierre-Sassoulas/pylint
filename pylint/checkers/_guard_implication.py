# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Tell whether the conditions where a name is used imply those that defined it.

Used by ``possibly-used-before-assignment``: a name defined under ``if <guard>:``
is safe to use where ``<guard>`` is known to hold. The conditions known to hold
where the name is used come from ``astroid.constraint.get_path_conditions``.

The reasoning is syntactic and conservative: two conditions are the same if they
read the same, after ``not``, ``is not``, ``!=`` and ``not in`` are turned into a
negation, and ``and`` / ``or`` are split. ``x == 1`` also rules out ``x == 2``.
Anything not understood can only keep the message.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from astroid import nodes
from astroid.constraint import condition_may_change, get_path_conditions

_NEGATED_OPERATORS = {"is not": "is", "!=": "==", "not in": "in"}

_Literal = tuple[str, bool]
"""A condition, by its source text after normalization, and whether it holds."""


@dataclass
class _Conjunction:
    """Conditions that all hold: plain literals, and disjunctions of conjunctions
    of which at least one holds.
    """

    literals: set[_Literal] = field(default_factory=set)
    disjunctions: list[list[_Conjunction]] = field(default_factory=list)
    constants: dict[_Literal, tuple[str, object]] = field(default_factory=dict)
    """For each ``x == <constant>`` literal: x's source and the constant."""
    equalities: dict[str, object] = field(default_factory=dict)
    """``x == <constant>`` conditions that hold: x's source -> the constant."""

    def add(self, test: nodes.NodeNG, holds: bool) -> None:
        """Add the fact that test is truthy if holds is True, falsy otherwise.

        Leave out what depends on a call: calling again may give another result.
        """
        if _has_call(test) and not isinstance(test, nodes.BoolOp | nodes.UnaryOp):
            return
        match test:
            case nodes.UnaryOp(op="not"):
                self.add(test.operand, not holds)
                return
            case nodes.BoolOp() if (test.op == "and") == holds:
                # ``a and b`` holds, or ``a or b`` fails: each operand does.
                for value in test.values:
                    self.add(value, holds)
                return
            case nodes.BoolOp():
                # ``a or b`` holds, or ``a and b`` fails: one operand does.
                if _has_call(test):
                    # Leaving out an alternative would make a stronger fact.
                    return
                alternatives = []
                for value in test.values:
                    alternative = _Conjunction()
                    alternative.add(value, holds)
                    alternatives.append(alternative)
                self.disjunctions.append(alternatives)
                return
            case nodes.NamedExpr():
                self.add(test.target, holds)
                return
            case nodes.Compare(ops=[(operator, right)]):
                left = test.left
                if isinstance(left, nodes.Const) and not isinstance(right, nodes.Const):
                    left, right = right, left
                if operator in _NEGATED_OPERATORS:
                    operator = _NEGATED_OPERATORS[operator]
                    holds = not holds
                literal = (f"{left.as_string()} {operator} {right.as_string()}", holds)
                self.literals.add(literal)
                if operator == "==" and isinstance(right, nodes.Const):
                    self.constants[literal] = (left.as_string(), right.value)
                    if holds:
                        self.equalities[left.as_string()] = right.value
                return
            case nodes.AssignName():
                self.literals.add((test.name, holds))
                return
        self.literals.add((test.as_string(), holds))

    def implies(self, conclusion: _Conjunction) -> bool:
        """Return True if these conditions make every condition of conclusion
        hold.
        """
        return all(
            self._implies_literal(literal, conclusion.constants.get(literal))
            for literal in conclusion.literals
        ) and all(
            self._implies_disjunction(disjunction)
            for disjunction in conclusion.disjunctions
        )

    def _implies_disjunction(self, disjunction: list[_Conjunction]) -> bool:
        """Return True if one of the alternatives in disjunction holds."""
        if any(self.implies(alternative) for alternative in disjunction):
            return True
        # Reason by cases on a disjunction of these conditions: it is enough
        # that each of its alternatives implies one of the conclusion's.
        return any(
            all(
                any(
                    self._assuming(index, case).implies(alternative)
                    for alternative in disjunction
                )
                for case in cases
            )
            for index, cases in enumerate(self.disjunctions)
        )

    def _assuming(self, index: int, case: _Conjunction) -> _Conjunction:
        """These conditions, with the disjunction at index replaced by case."""
        return _Conjunction(
            literals=self.literals | case.literals,
            disjunctions=[
                *self.disjunctions[:index],
                *self.disjunctions[index + 1 :],
                *case.disjunctions,
            ],
            equalities={**self.equalities, **case.equalities},
        )

    def _implies_literal(
        self, literal: _Literal, constant: tuple[str, object] | None
    ) -> bool:
        if literal in self.literals:
            return True
        if literal[1] or constant is None:
            return False
        # ``x == 1`` holds, so ``x == 2`` fails. ``1 == 1.0``: not different.
        left, value = constant
        return left in self.equalities and self.equalities[left] != value


def _definition_conditions(
    other_node: nodes.NodeNG,
    other_if: nodes.If,
    defines_name: Callable[[nodes.If], bool],
) -> list[tuple[nodes.NodeNG, bool, nodes.If]] | None:
    """Conditions under which ``other_if`` certainly defines the name that
    ``other_node`` defines, as ``(test, holds, if)``.

    An ``if`` inside ``other_if`` that defines the name in all its branches, or
    raises or returns, needs no condition: ``defines_name`` tells.

    None if a statement other than ``if`` (a loop, ``try``...) lies between
    them: the conditions alone would not be enough.
    """
    conditions: list[tuple[nodes.NodeNG, bool, nodes.If]] = []
    child = other_node.statement()
    for parent in child.node_ancestors():
        if not isinstance(parent, nodes.If):
            return None
        if parent is not other_if and defines_name(parent):
            conditions = []
        else:
            conditions.append((parent.test, child in parent.body, parent))
        if parent is other_if:
            return conditions
        child = parent
    return None  # pragma: no cover  # other_if is an ancestor of other_node


_PURE_BUILTINS = frozenset(("callable", "hasattr", "isinstance", "issubclass", "len"))
"""Builtins that give the same result when called again on the same names."""


def _has_call(test: nodes.NodeNG) -> bool:
    """A call may return something else when called again.

    Not one in the value of an assignment expression: the condition is about
    the name it binds, whose reassignments are tracked. Not a call to a builtin
    in ``_PURE_BUILTINS``.
    """
    if isinstance(test, nodes.NamedExpr):
        return False
    return any(
        not _is_pure_builtin_call(call)
        for call in test.nodes_of_class(nodes.Call, skip_klass=nodes.NamedExpr)
    )


def _is_pure_builtin_call(call: nodes.Call) -> bool:
    if not (isinstance(call.func, nodes.Name) and call.func.name in _PURE_BUILTINS):
        return False
    scope, _ = call.func.lookup(call.func.name)
    return isinstance(scope, nodes.Module) and scope.name == "builtins"


def _changes_between(
    test: nodes.NodeNG,
    owner: nodes.NodeNG,
    other_test: nodes.NodeNG,
    other_owner: nodes.NodeNG,
) -> bool:
    """Return True if a name read by the test that runs first may be assigned
    before the other test is done: they may not be about the same values.
    """
    if (test.lineno, test.col_offset) > (other_test.lineno, other_test.col_offset):
        test, owner, other_test, other_owner = other_test, other_owner, test, owner
    return bool(condition_may_change(test, owner, other_test))


def node_guarded_by_implied_condition(
    node: nodes.NodeNG,
    other_if: nodes.If,
    other_node: nodes.NodeNG,
    defines_name: Callable[[nodes.If], bool],
) -> bool:
    """Return True if every path reaching ``node`` ran ``other_node``, the
    definition in ``other_if``: the conditions known to hold at ``node`` imply the.

    conditions under which ``other_if`` runs ``other_node``, and those have not
    changed since.
    """
    if other_if.frame() is not node.frame():
        return False
    definition = _definition_conditions(other_node, other_if, defines_name)
    if definition is None:
        return False
    if any(_has_call(test) for test, _, _ in definition):
        return False
    premises = _Conjunction()
    for condition in get_path_conditions(node, still_holding=False):
        if not any(
            _changes_between(condition.test, condition.owner, test, owner)
            for test, _, owner in definition
        ):
            premises.add(condition.test, condition.holds)
    conclusion = _Conjunction()
    for test, holds, _ in definition:
        conclusion.add(test, holds)
    return premises.implies(conclusion)
