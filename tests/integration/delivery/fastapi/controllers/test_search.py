from dataclasses import dataclass
from uuid import uuid4

import pytest
from diwire import Container
from fastapi import status

from search_api.core.search.dtos.search_hit_dto import SearchHitDTO
from search_api.core.search.enums.search_hit_type_enum import SearchHitTypeEnum
from search_api.core.search.field_types import SearchText
from search_api.core.search.gateways.search_gateway import SearchGateway
from tests._support.api_client_factory import ApiClientFactory


@dataclass(kw_only=True, slots=True)
class FakeSearchGateway(SearchGateway):
    results: list[SearchHitDTO]
    received_texts: list[SearchText]

    async def search(self, *, text: SearchText) -> list[SearchHitDTO]:
        self.received_texts.append(text)
        return self.results


class TestSearchController:
    async def test_returns_results_from_overridden_gateway(
        self,
        container: Container,
        api_client_factory: ApiClientFactory,
    ) -> None:
        client_id = uuid4()
        gateway = FakeSearchGateway(
            results=[SearchHitDTO(type=SearchHitTypeEnum.CLIENT, id=client_id, score=0.9)],
            received_texts=[],
        )
        container.add_instance(gateway, provides=SearchGateway)

        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params={"q": "  NevisWealth "})

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == [{"type": "client", "id": str(client_id), "score": 0.9}]
        assert gateway.received_texts == ["NevisWealth"]

    @pytest.mark.parametrize(
        "params",
        [pytest.param({}, id="missing"), pytest.param({"q": "   "}, id="blank")],
    )
    async def test_invalid_query_returns_422(
        self,
        api_client_factory: ApiClientFactory,
        params: dict[str, str],
    ) -> None:
        async with api_client_factory.create() as api_client:
            response = await api_client.get("/search", params=params)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
