"""A name bound by a ``type`` statement (a TypeVar) cannot be raised."""
# pylint: disable=missing-docstring

def raise_typevar[T]():
    raise T  # [raising-bad-type]
