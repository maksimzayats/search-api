from search_api.core.clients.services.document_passage_service import DocumentPassageService


def test_joins_title_summary_and_chunk_with_blank_lines(
    document_passage_service: DocumentPassageService,
) -> None:
    passage = document_passage_service.build(
        title="Utility bill, March 2026",
        summary="Usable as proof of address.",
        chunk="Electricity bill for 12 Baker Street, London.",
    )

    assert passage == (
        "Utility bill, March 2026\n\nUsable as proof of address.\n\n"
        "Electricity bill for 12 Baker Street, London."
    )


def test_leaves_out_a_missing_summary(
    document_passage_service: DocumentPassageService,
) -> None:
    passage = document_passage_service.build(
        title="Utility bill, March 2026",
        summary=None,
        chunk="Electricity bill for 12 Baker Street, London.",
    )

    assert passage == "Utility bill, March 2026\n\nElectricity bill for 12 Baker Street, London."
