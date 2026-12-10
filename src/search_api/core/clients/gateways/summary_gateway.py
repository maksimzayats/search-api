from abc import abstractmethod

from search_api.core.clients.field_types import DocumentContent, DocumentSummary, DocumentTitle
from search_api.foundation.gateway import Gateway


class SummaryGateway(Gateway):
    """Port to an LLM that summarizes documents. Never call it inside a transaction."""

    __slots__ = ()

    @abstractmethod
    async def summarize(
        self,
        *,
        title: DocumentTitle,
        content: DocumentContent,
    ) -> DocumentSummary:
        """Return 1-2 sentences: what the document is and what an advisor uses it for.

        Return None if no summary is available (not configured, or the LLM call failed).
        Never raise for an LLM error: a document without a summary is still stored.
        """
