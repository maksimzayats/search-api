"""Port for generating short advisor-focused summaries of uploaded documents."""

from abc import abstractmethod

from search_api.core.clients.field_types import DocumentContent, DocumentSummary, DocumentTitle
from search_api.foundation.gateway import Gateway


class SummaryGateway(Gateway):
    """Port to an LLM that summarizes documents. Never call it inside a transaction.

    The summary bridges domain vocabulary at ingest time (for example turning an electricity
    bill into "usable as proof of address") so search needs no LLM calls.

    Example:
        `summarize(title="Scan 2026-11-03", content="Electricity bill from Iberdrola...")` ->
        `"October 2026 electricity bill from Iberdrola; usable as proof of address."`
    """

    __slots__ = ()

    @abstractmethod
    async def summarize(
        self,
        *,
        title: DocumentTitle,
        content: DocumentContent,
    ) -> DocumentSummary:
        """Return 1-2 sentences: what the document is and what an advisor uses it for.

        Return `None` if no summary is available (not configured, or the LLM call failed).
        Never raise for an LLM error: a document without a summary is still stored.

        Example:
            `title="Utility bill"`, `content="Iberdrola electricity for Oct 2026, 96.15 EUR."`
            -> `"October 2026 electricity bill from Iberdrola; usable as proof of address."`
            (or `None` when no API key is set).
        """
