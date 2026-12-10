import asyncio
from dataclasses import dataclass
from types import TracebackType

from diwire import (
    AsyncProvider,
    Container,
    DependencyRegistrationPolicy,
    Injected,
    MissingPolicy,
)

from search_api.foundation.resource import Resource


class OpenedThing:
    """The object that the resource opens, like an engine or a client."""


@dataclass(kw_only=True, slots=True)
class ResourceRecorder:
    opened: int = 0
    closed: int = 0


@dataclass(kw_only=True, slots=True)
class RecordingResource(Resource[OpenedThing]):
    _recorder: Injected[ResourceRecorder]

    async def __aenter__(self) -> OpenedThing:
        """Count the open and return a new object."""
        self._recorder.opened += 1
        await asyncio.sleep(0)  # Let a second first-use request run meanwhile.
        return OpenedThing()

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Count the close."""
        self._recorder.closed += 1


@dataclass(kw_only=True, slots=True)
class ThingConsumer:
    _thing: Injected[AsyncProvider[OpenedThing]]

    async def thing(self) -> OpenedThing:
        return await self._thing()


def _container(*, recorder: ResourceRecorder) -> Container:
    """Return a container with the same policies as `ioc/container.py`."""
    container = Container(
        missing_policy=MissingPolicy.ERROR,
        dependency_registration_policy=DependencyRegistrationPolicy.IGNORE,
    )
    container.add_instance(recorder)
    container.add_context_manager(RecordingResource, provides=OpenedThing)
    container.add(ThingConsumer)
    return container


class TestResourceLifetime:
    async def test_resolving_a_consumer_opens_nothing(self) -> None:
        recorder = ResourceRecorder()
        container = _container(recorder=recorder)

        container.resolve(ThingConsumer)

        assert recorder.opened == 0
        await container.aclose()

    async def test_first_use_opens_once_and_close_closes_once(self) -> None:
        recorder = ResourceRecorder()
        container = _container(recorder=recorder)
        consumer = container.resolve(ThingConsumer)

        first, second = await asyncio.gather(consumer.thing(), consumer.thing())
        await container.aclose()

        assert first is second
        assert (recorder.opened, recorder.closed) == (1, 1)
