"""Role base class for application use cases."""


class UseCase:
    """Role: one application action with a single `execute` method.

    A use case orchestrates repositories, gateways, services, and transactions, and returns
    its own `Result`. It never imports another use case or a controller.

    Example:
        `AddClientDocumentUseCase.execute(command=...)` -> checks client, chunks text,
        summarizes via Claude, embeds chunks, and stores document + chunks.
    """

    __slots__ = ()
