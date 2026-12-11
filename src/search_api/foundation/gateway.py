"""Role base class for external-capability ports and adapters."""

from abc import ABC


class Gateway(ABC):  # noqa: B024
    """Role: port to an external capability (LLM, local ML model), or its adapter.

    Gateways never take a `Transaction`; call them outside database transactions so network
    or CPU work never holds a Postgres connection open.

    Example:
        `SummaryGateway` (port) -> `AnthropicSummaryGateway` (adapter) calls Claude and
        returns a 1-2 sentence summary or `None`.
    """

    __slots__ = ()
