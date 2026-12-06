# Licensed under the GPL: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html
# For details: https://github.com/pylint-dev/pylint/blob/main/LICENSE
# Copyright (c) https://github.com/pylint-dev/pylint/blob/main/CONTRIBUTORS.txt

"""Tell whether the conditions where a name is used imply those that defined it.

Used by ``possibly-used-before-assignment``: a name defined under ``if <guard>:``
is safe to use where ``<guard>`` is known to hold. The conditions come from
``astroid.constraint.get_path_conditions``, and ``astroid.constraint.conditions_imply``
compares them.
"""

from __future__ import annotations

from collections.abc import Callable

from astroid import nodes
from astroid.constraint import PathCondition, conditions_imply, get_path_conditions


def _definition_conditions(
    other_node: nodes.NodeNG,
    other_if: nodes.If,
    defines_name: Callable[[nodes.If], bool],
) -> list[PathCondition] | None:
    """Conditions under which ``other_if`` certainly defines the name that
    ``other_node`` defines.

    An ``if`` inside ``other_if`` that defines the name in all its branches, or
    raises or returns, needs no condition: ``defines_name`` tells.

    None if a statement other than ``if`` (a loop, ``try``...) lies between
    them: the conditions alone would not be enough.
    """
    conditions: list[PathCondition] = []
    child = other_node.statement()
    for parent in child.node_ancestors():
        if not isinstance(parent, nodes.If):
            return None
        if parent is not other_if and defines_name(parent):
            conditions = []
        else:
            conditions.append(PathCondition(parent, parent.test, child in parent.body))
        if parent is other_if:
            return conditions
        child = parent
    return None  # pragma: no cover  # other_if is an ancestor of other_node


def node_guarded_by_implied_condition(
    node: nodes.NodeNG,
    other_if: nodes.If,
    other_node: nodes.NodeNG,
    defines_name: Callable[[nodes.If], bool],
) -> bool:
    """Return True if every path reaching ``node`` ran ``other_node``, the
    definition in ``other_if``: the conditions known to hold at ``node`` imply.

    the conditions under which ``other_if`` runs ``other_node``, and those have
    not changed since.
    """
    if other_if.frame() is not node.frame():
        return False
    definition = _definition_conditions(other_node, other_if, defines_name)
    if definition is None:
        return False
    return bool(
        conditions_imply(get_path_conditions(node, still_holding=False), definition)
    )
