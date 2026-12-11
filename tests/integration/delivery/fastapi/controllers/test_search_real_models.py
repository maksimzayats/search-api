import pytest
from fastapi import status

from tests._support.api_client_factory import ApiClientFactory
from tests._support.search_corpus import SearchCorpus


@pytest.fixture
def search_corpus(full_search_corpus: SearchCorpus) -> SearchCorpus:
    """Keep the original real-model regression on John and his three documents."""
    return SearchCorpus(
        clients={"john": full_search_corpus.clients["john"]},
        documents={
            key: full_search_corpus.documents[key]
            for key in ("london-bill", "portfolio", "meeting")
        },
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            "address proof",
            [("document", "Utility bill, March 2026")],
            id="address-proof",
        ),
        pytest.param("NevisWealth", [("client", None)], id="neviswealth"),
        pytest.param("xqzv blorf", [], id="nonsense"),
    ],
)
@pytest.mark.usefixtures("indexed_corpus")
@pytest.mark.slow
async def test_search(
    api_client_factory: ApiClientFactory,
    text: str,
    expected: list[tuple[str, str | None]],
) -> None:
    async with api_client_factory.create() as api_client:
        response = await api_client.get("/search", params={"q": text})

    assert response.status_code == status.HTTP_200_OK
    hits = response.json()
    assert [
        (hit["type"], hit["document"]["title"] if hit["document"] else None) for hit in hits
    ] == expected
