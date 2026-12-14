"""The ``exceptiongroup`` backport works on every version, unlike the builtin."""
# pylint: disable=missing-function-docstring, missing-class-docstring, import-error
import sys

if sys.version_info < (3, 11):
    from exceptiongroup import ExceptionGroup  # pylint: disable=redefined-builtin


def raise_group():
    raise ExceptionGroup("there were problems", [OSError("error 1")])


try:
    raise_group()
except ExceptionGroup as group:
    print(group.exceptions)


def raise_local_group():
    class ExceptionGroup(Exception):  # pylint: disable=redefined-outer-name
        pass

    raise ExceptionGroup("defined right here")
