"""The examples of TASK.md, over HTTP, with the real local models. Run: uv run pytest -m slow."""

from dataclasses import dataclass

import pytest
from diwire import Container
from fastapi import status

from search_api.embedder import Embedder, FastembedEmbedder
from search_api.reranker import FastembedReranker, Reranker
from search_api.summarizer import Summarizer
from tests.support import open_api_client

# Title -> (summary in the style of the summary prompt, content).
DOCUMENTS = {
    "Scan 2026-03-14": (
        (
            "Electricity bill from British Gas for 12 Baker Street, London, for March 2026; "
            "usable as proof of address."
        ),
        (
            "British Gas utility bill for electricity. Account holder: John Doe. Supply address: "
            "12 Baker Street, London NW1 6XE. Period: 1-31 March 2026. Amount due: 84.20 GBP."
        ),
    ),
    "Portfolio review 2026": (
        (
            "Annual review of the client's investment portfolio; shows asset allocation and "
            "returns, needed for the risk profile."
        ),
        (
            "The portfolio holds 60% equities and 40% bonds. Return this year: 6.1%. "
            "We recommend no change to the allocation."
        ),
    ),
    "Meeting notes, January": (
        "Notes from a client meeting about retirement plans; useful for financial planning.",
        "John plans to retire in 2030 and wants a steady income. He asked about annuities.",
    ),
}


@dataclass(kw_only=True, slots=True)
class SummarizerByTitle(Summarizer):
    """Stands in for Claude: returns the summary of DOCUMENTS."""

    async def summarize(self, *, title: str, content: str) -> str | None:
        return DOCUMENTS[title][0]


@pytest.mark.slow
class TestSearchWithRealModels:
    @pytest.mark.parametrize(
        ("query", "expected"),
        [
            pytest.param("address proof", [("document", "Scan 2026-03-14")], id="address-proof"),
            pytest.param("NevisWealth", [("client", None)], id="neviswealth"),
            pytest.param("xqzv blorf", [], id="nonsense"),
        ],
    )
    async def test_search(
        self,
        container: Container,
        query: str,
        expected: list[tuple[str, str | None]],
    ) -> None:
        container.add(FastembedEmbedder, provides=Embedder)
        container.add(FastembedReranker, provides=Reranker)
        container.add_instance(SummarizerByTitle(), provides=Summarizer)

        async with open_api_client(container=container) as api_client:
            created = await api_client.post(
                "/clients",
                json={
                    "first_name": "John",
                    "last_name": "Doe",
                    "email": "john.doe@neviswealth.com",
                },
            )
            for title, (_, content) in DOCUMENTS.items():
                await api_client.post(
                    f"/clients/{created.json()['id']}/documents",
                    json={"title": title, "content": content},
                )
            response = await api_client.get("/search", params={"q": query})

        assert response.status_code == status.HTTP_200_OK
        assert [
            (hit["type"], hit["document"]["title"] if hit["document"] else None)
            for hit in response.json()
        ] == expected
