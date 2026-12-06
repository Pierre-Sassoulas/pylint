"""A name defined under a guard is safe where the conditions imply that guard."""
# pylint: disable=missing-docstring,invalid-name,using-constant-test,unneeded-not


def or_guard_then_one_operand(a, b):
    if a or b:
        value = 1
    if a:
        print(value)


def de_morgan(a, b):
    if a or b:
        value = 1
    if not (not a and not b):
        print(value)


def else_of_negation(a):
    if a:
        value = 1
    if not a:
        pass
    else:
        print(value)


def elif_branch(color):
    if color == 1:
        value = "red"
    elif color == 2:
        value = "blue"
    if color == 2:
        print(value)


def elif_branch_not_implied(color):
    if color == 1:
        value = "red"
    elif color == 2:
        value = "blue"
    if color == 3:
        print(value)  # [possibly-used-before-assignment]


def equal_values_are_not_different(number):
    if number == 1:
        pass
    elif number == 2:
        value = 1
    if number == 2.0:
        print(value)  # [possibly-used-before-assignment]


def none_checks(obj):
    if obj is not None:
        value = 1
    if not obj is None:
        print(value)


def none_check_in_or(obj):
    if obj is not None:
        value = 1
    return obj is None or value


def conditional_expression(obj):
    if obj is not None:
        value = 1
    return None if obj is None else value


def reassigned_between(a):
    if a:
        value = 1
    a = not a
    if a or not a:
        print(value)  # [possibly-used-before-assignment]


def reassigned_in_body(a):
    if a:
        value = 1
        a = None
    if not not a:
        print(value)  # [possibly-used-before-assignment]


def reassigned_by_walrus(a, b):
    if a:
        value = 1
    if (a := b) and a:
        print(value)  # [possibly-used-before-assignment]


def walrus_guard(get):
    if flag := get():
        value = 1
    if not not flag:
        print(value)


def nested_guards(a, b):
    if a:
        if b:
            value = 1
    if b and a:
        print(value)


def nested_guards_not_implied(a, b):
    if a:
        if b:
            value = 1
    if a and not not a:
        print(value)  # [possibly-used-before-assignment]


def nested_guards_same_test(a, b):
    if a:
        if b:
            value = 1
    if a:
        print(value)  # [possibly-used-before-assignment]


def calls_may_differ(func):
    if func():
        value = 1
    if func() and func():
        print(value)  # [possibly-used-before-assignment]


def loop_between(a, items):
    if a:
        for _ in items:
            value = 1
    if a:
        print(value)  # [possibly-used-before-assignment]


def attribute_guard(obj):
    if obj.ready:
        value = 1
    if obj.ready and obj.size:
        print(value)


def attribute_reassigned(obj):
    if obj.ready:
        value = 1
    obj.ready = False
    if obj.ready:
        print(value)  # [possibly-used-before-assignment]


def numbers_are_not_compared(number):
    """No reasoning on number ranges: number > 10 implies number > 5."""
    if number > 5:
        value = 1
    if number > 10:
        print(value)  # [possibly-used-before-assignment]


def call_beside_the_guard(a, func):
    if a:
        value = 1
    if func() and a:
        print(value)


def call_in_an_alternative(a, func):
    if a:
        value = 1
    if a or func():
        print(value)  # [possibly-used-before-assignment]


def defined_in_all_inner_branches(a, b):
    if a:
        if b:
            value = 1
        else:
            value = 2
    if a:
        print(value)


def defined_or_raised_in_inner_branches(a, b):
    if a:
        if b:
            value = 1
        elif not b:
            raise ValueError
        else:
            value = 2
    if not not a:
        print(value)


def guard_rebound_after_the_use_test(a):
    if a:
        value = 1
    if a:
        a = None
        print(value)


def enclosing_guard_changed_before_definition(a, b):
    if a:
        a = b
        if a:
            value = 1
        print(value)  # [possibly-used-before-assignment]


def builtin_guards(obj):
    if isinstance(obj, dict) and hasattr(obj, "keys"):
        value = 1
    if hasattr(obj, "keys") and isinstance(obj, dict):
        print(value)


def shadowed_builtin(obj, isinstance):  # pylint: disable=redefined-builtin
    if isinstance(obj, dict):
        value = 1
    if isinstance(obj, dict):
        print(value)  # [possibly-used-before-assignment]


def isinstance_tuple(obj):
    if isinstance(obj, (int, str)):
        value = 1
    if isinstance(obj, int):
        print(value)


def none_is_falsy(obj):
    if not obj:
        value = 1
    if obj is None:
        print(value)


def by_cases(a, b, c):
    if a:
        value = 1
    if (a and b) or (a and c):
        print(value)


def subscript_reassigned(data):
    if data["ready"]:
        value = 1
    data["ready"] = False
    if data["ready"]:
        print(value)  # [possibly-used-before-assignment]
