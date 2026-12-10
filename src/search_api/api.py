from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID, uuid4

from diwire import Injected
from fastapi import FastAPI, HTTPException, Path, Query, status

from search_api.database import ClientRow, Database
from search_api.documents import AddDocument, ClientNotFoundError
from search_api.repositories import ClientRepository, EmailAlreadyExistsError
from search_api.schemas import Client, ClientCreate, Document, DocumentCreate, SearchHit
from search_api.search import Search


@dataclass(kw_only=True, slots=True)
class Api:
    """The three HTTP routes."""

    _database: Injected[Database]
    _clients: Injected[ClientRepository]
    _add_document: Injected[AddDocument]
    _search: Injected[Search]

    def create_app(self) -> FastAPI:
        app = FastAPI(title="Search API", version="1.0.0", lifespan=self._lifespan)
        app.add_api_route(
            "/clients",
            self.create_client,
            methods=["POST"],
            status_code=status.HTTP_201_CREATED,
            responses={409: {"description": "A client with this email already exists."}},
        )
        app.add_api_route(
            "/clients/{id}/documents",
            self.add_document,
            methods=["POST"],
            status_code=status.HTTP_201_CREATED,
            responses={404: {"description": "Client not found."}},
        )
        app.add_api_route("/search", self.search, methods=["GET"])
        return app

    async def create_client(self, *, body: ClientCreate) -> Client:
        """Create a client."""
        client = ClientRow(
            id=uuid4(),
            first_name=body.first_name,
            last_name=body.last_name,
            email=body.email,
            description=body.description,
            social_links=body.social_links,
        )
        try:
            await self._clients.add(client=client)
        except EmailAlreadyExistsError as error:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "A client with this email already exists."
            ) from error
        return Client.model_validate(client)

    async def add_document(
        self,
        *,
        client_id: Annotated[UUID, Path(alias="id")],
        body: DocumentCreate,
    ) -> Document:
        """Add a document to a client.

        The document becomes searchable. If `ANTHROPIC_API_KEY` is set, Claude writes its
        `summary` first.
        """
        try:
            document = await self._add_document.execute(
                client_id=client_id, title=body.title, content=body.content
            )
        except ClientNotFoundError as error:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Client not found.") from error
        return Document.model_validate(document)

    async def search(
        self,
        *,
        q: Annotated[
            str,
            Query(min_length=1, max_length=500, examples=["NevisWealth", "address proof"]),
        ],
    ) -> list[SearchHit]:
        """Search clients and documents.

        Returns the clients that match by name, email, or description (typos allowed), and
        the documents that match by their words or by their meaning, in one list sorted by
        `score`. At most 10 clients and 10 documents. No match: `[]`.
        """
        return await self._search.execute(query=q)

    @asynccontextmanager
    async def _lifespan(self, _app: FastAPI) -> AsyncIterator[None]:
        yield
        await self._database.close()
