"""A name bound by a ``type`` statement (a TypeVar) is not a context manager."""
# pylint: disable=missing-docstring

type Alias[T] = int

with T:  # [not-context-manager]
    pass


async def use_typevar():
    async with T:  # [not-async-context-manager]
        pass
