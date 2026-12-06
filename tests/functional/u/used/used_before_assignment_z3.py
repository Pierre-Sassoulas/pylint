"""Implied guard conditions proven with z3 (#9662)."""
# pylint: disable=missing-docstring,invalid-name,using-constant-test,chained-comparison,unneeded-not
def range_implied(x: int):
    if x > 5:
        value = 1
    if x > 10:
        print(value)  # OK


def range_not_implied(x: int):
    if x > 5:
        value = 1
    if x > 3:
        print(value)  # [possibly-used-before-assignment]


def de_morgan(a, b):
    if a or b:
        value = 1
    if not (not a and not b):
        print(value)  # OK


def else_of_not(a):
    if a:
        value = 1
    if not a:
        pass
    else:
        print(value)  # OK


def elif_implied(color):
    if color == 1:
        value = "red"
    elif color == 2:
        value = "blue"
    if color == 2:
        print(value)  # OK


def elif_not_implied(color):
    if color == 1:
        value = "red"
    elif color == 2:
        value = "blue"
    if color == 3:
        print(value)  # [possibly-used-before-assignment]


def else_branch_def(color):
    if color == 1:
        value = "red"
    else:
        value = "blue"
    print(value)  # OK (always defined; existing logic)


def orelse_def(x: int):
    if x < 0:
        pass
    else:
        value = 1
    if x > 2:
        print(value)  # OK


def none_check(obj_or_none):
    if obj_or_none is not None:
        value = 1
    if not obj_or_none is None:
        print(value)  # OK


def reassigned(x: int):
    if x > 5:
        value = 1
    x = 0
    if x > 10:
        print(value)  # [possibly-used-before-assignment]


def reassigned_in_body(x: int):
    if x > 5:
        value = 1
        x = 0
    if x > 10:
        print(value)  # [possibly-used-before-assignment]


def walrus_reassign(x: int, y):
    if x > 5:
        value = 1
    if (x := y) > 10:
        print(value)  # [possibly-used-before-assignment]


def nested_implied(a, b):
    if a:
        if b:
            value = 1
    if b and a:
        print(value)  # OK


def nested_not_implied(a, b):
    if a:
        if b:
            value = 1
    if a:
        print(value)  # false negative: exact-match path, before z3


def calls(f):
    if f() > 5:
        value = 1
    if f() > 10:
        print(value)  # [possibly-used-before-assignment]


def loop_between(a, items):
    if a:
        for _ in items:
            value = 1
    if a and a:
        print(value)  # false negative: and-ed guard path, before z3


def ifexp(x: int):
    if 0 < x < 10:
        value = 1
    print(value if 2 <= x <= 9 else 0)  # OK


def in_boolop(x: int):
    if x >= 1:
        value = 1
    return x > 3 and value  # OK


def in_or(x: int):
    if x >= 1:
        value = 1
    return x < 3 or value  # OK: x >= 3


def two_names_compared(x, y):
    if x > y:
        value = 1
    if y < x:
        print(value)  # [possibly-used-before-assignment]


def attribute(obj):
    if obj.size > 5:
        value = 1
    if obj.size > 6:
        print(value)  # OK


def float_gap(x):
    if x >= 2:
        value = 1
    if x > 1:
        print(value)  # [possibly-used-before-assignment]


def float_literal(x):
    if x > 1.5:
        value = 1
    if x > 2.5:
        print(value)  # OK


def attribute_reassigned(obj):
    if obj.size > 5:
        value = 1
    obj.size = 0
    if obj.size > 6:
        print(value)  # [possibly-used-before-assignment]
