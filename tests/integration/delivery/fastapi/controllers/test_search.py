from dataclasses import dataclass
from uuid import uuid4

import pytest
from diwire import Container
from fastapi import status
from fastapi.testclient import TestClient

from search_api.core.search.dtos.search_result_dto import SearchResultDTO
from search_api.core.search.enums.search_result_type_enum import SearchResultTypeEnum
from search_api.core.search.gateways.search_gateway import SearchGateway
from search_api.delivery.fastapi.factory import FastAPIFactory


@dataclass(kw_only=True, slots=True)
class FakeSearchGateway(SearchGateway):
    results: list[SearchResultDTO]
    received_texts: list[str]

    async def search(self, *, text: str) -> list[SearchResultDTO]:
        self.received_texts.append(text)
        return self.results


class TestSearchController:
    def test_returns_results_from_overridden_gateway(self, container: Container) -> None:
        client_id = uuid4()
        gateway = FakeSearchGateway(
            results=[SearchResultDTO(type=SearchResultTypeEnum.CLIENT, id=client_id, score=0.9)],
            received_texts=[],
        )
        container.add_instance(gateway, provides=SearchGateway)
        client = TestClient(container.resolve(FastAPIFactory).create())

        response = client.get("/search", params={"q": "  NevisWealth "})

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == [{"type": "client", "id": str(client_id), "score": 0.9}]
        assert gateway.received_texts == ["NevisWealth"]

    @pytest.mark.parametrize("params", [{}, {"q": "   "}], ids=["missing", "blank"])
    def test_invalid_query_returns_422(self, container: Container, params: dict[str, str]) -> None:
        client = TestClient(container.resolve(FastAPIFactory).create())

        response = client.get("/search", params=params)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
