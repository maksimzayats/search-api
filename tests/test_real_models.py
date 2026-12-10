"""The examples of TASK.md, over HTTP, with the real local models. Run: uv run pytest -m slow."""

from dataclasses import dataclass

import pytest
from diwire import Container
from fastapi import status

from search_api.embedder import Embedder, FastembedEmbedder
from search_api.reranker import FastembedReranker, Reranker
from search_api.summarizer import Summarizer
from tests.support import open_api_client

CONTENTS = {
    "Scan 2026-03-14": (
        "British Gas utility bill for electricity. Account holder: John Doe. Supply address: "
        "12 Baker Street, London NW1 6XE. Period: 1-31 March 2026. Amount due: 84.20 GBP."
    ),
    "Portfolio review 2026": (
        "The portfolio holds 60% equities and 40% bonds. Return this year: 6.1%. "
        "We recommend no change to the allocation."
    ),
    "Meeting notes, January": (
        "John plans to retire in 2030 and wants a steady income. He asked about annuities."
    ),
}
# Written by hand in the style of the summary prompt.
SUMMARIES = {
    "Scan 2026-03-14": (
        "Electricity bill from British Gas for 12 Baker Street, London, for March 2026; "
        "usable as proof of address."
    ),
    "Portfolio review 2026": (
        "Annual review of the client's investment portfolio; shows asset allocation and "
        "returns, needed for the risk profile."
    ),
    "Meeting notes, January": (
        "Notes from a client meeting about retirement plans; useful for financial planning."
    ),
}


@dataclass(kw_only=True, slots=True)
class HandWrittenSummarizer(Summarizer):
    """Stands in for Claude."""

    async def summarize(self, *, title: str, content: str) -> str | None:
        return SUMMARIES[title]


@pytest.mark.slow
class TestSearchWithRealModels:
    async def test_the_examples_of_the_task(self, container: Container) -> None:
        container.add(FastembedEmbedder, provides=Embedder)
        container.add(FastembedReranker, provides=Reranker)
        container.add_instance(HandWrittenSummarizer(), provides=Summarizer)

        async with open_api_client(container=container) as api_client:
            client = await api_client.post(
                "/clients",
                json={
                    "first_name": "John",
                    "last_name": "Doe",
                    "email": "john.doe@neviswealth.com",
                },
            )
            documents = [
                await api_client.post(
                    f"/clients/{client.json()['id']}/documents",
                    json={"title": title, "content": content},
                )
                for title, content in CONTENTS.items()
            ]
            by_email = await api_client.get("/search", params={"q": "NevisWealth"})
            by_meaning = await api_client.get("/search", params={"q": "address proof"})
            nonsense = await api_client.get("/search", params={"q": "xqzv blorf"})

        created = [client, *documents]
        assert {response.status_code for response in created} == {status.HTTP_201_CREATED}
        assert [hit["client"]["email"] for hit in by_email.json()] == ["john.doe@neviswealth.com"]
        assert [hit["document"]["title"] for hit in by_meaning.json()] == ["Scan 2026-03-14"]
        assert nonsense.json() == []
