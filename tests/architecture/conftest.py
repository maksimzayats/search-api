import pytest
from diwire import Container
from fastapi import FastAPI

from search_api.delivery.fastapi.factory import FastAPIFactory
from tests._support.unstarted_app_lifespan import unstarted_app_lifespan


@pytest.fixture
def app(app_container: Container) -> FastAPI:
    factory = app_container.resolve(FastAPIFactory)
    return factory.create(lifespan=unstarted_app_lifespan)
