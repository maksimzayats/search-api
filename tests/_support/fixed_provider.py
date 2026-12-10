from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True, slots=True)
class FixedProvider[ValueT]:
    """An `AsyncProvider` that returns the given object: a loaded model or an open engine.

    Tests that build a component by hand pass it where the container passes the provider of
    a `Resource`.
    """

    value_to_provide: ValueT

    async def __call__(self) -> ValueT:
        """Return the object."""
        return self.value_to_provide
