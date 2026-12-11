"""Checked-in records to index through the two public write endpoints."""

from dataclasses import dataclass

from httpx2 import AsyncClient
from pydantic import BaseModel

from search_api.core.clients.field_types import DocumentContent, DocumentSummary, DocumentTitle
from search_api.core.clients.gateways.summary_gateway import SummaryGateway
from search_api.delivery.fastapi.schemas.clients_schema import CreateClientRequestSchema


class CorpusDocument(BaseModel):
    owner: str
    title: str
    content: str
    summary: str | None


class SearchCorpus(BaseModel):
    clients: dict[str, CreateClientRequestSchema]
    documents: dict[str, CorpusDocument]

    async def index(self, *, api_client: AsyncClient) -> dict[str, str]:
        """Map generated IDs to stable labels so hits can be scored across fresh databases."""
        client_ids: dict[str, str] = {}
        for label, client in self.clients.items():
            response = await api_client.post("/clients", json=client.model_dump(mode="json"))
            response.raise_for_status()
            client_ids[label] = response.json()["id"]

        labels = {client_id: label for label, client_id in client_ids.items()}
        for label, document in self.documents.items():
            response = await api_client.post(
                f"/clients/{client_ids[document.owner]}/documents",
                json={"title": document.title, "content": document.content},
            )
            response.raise_for_status()
            assert response.json()["summary"] == document.summary
            labels[response.json()["id"]] = label
        return labels


@dataclass(frozen=True, slots=True, kw_only=True)
class CorpusSummaryGateway(SummaryGateway):
    """Replay the corpus summaries during indexing. Retrieval uses the real local models."""

    summaries: dict[tuple[str, str], str | None]

    async def summarize(self, *, title: DocumentTitle, content: DocumentContent) -> DocumentSummary:
        return self.summaries[title, content]
