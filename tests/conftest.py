from collections.abc import AsyncIterator

import pytest
from diwire import Container

from search_api.core.search.settings.search_settings import SearchSettings
from search_api.ioc.container import create_container


@pytest.fixture
def app_container() -> Container:
    """Start with the same registrations as the application, without opening resources."""
    container = create_container()
    container.add_instance(SearchSettings.model_construct())
    return container


@pytest.fixture
async def model_container(app_container: Container) -> AsyncIterator[Container]:
    """Close lazy model resources even when a test fails."""
    try:
        yield app_container
    finally:
        await app_container.aclose()
