import pytest

from search_api.core.search.services.query_cleanup_service import QueryCleanupService


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("address proof", id="plain words"),
        pytest.param("NevisWealth", id="case is kept"),
        pytest.param("john.doe@neviswealth.com", id="email"),
        pytest.param("Jürgen Böttcher", id="accents are kept"),
        pytest.param("O'Brien", id="apostrophe in a name"),
        pytest.param("Scan 2026-11-03", id="date with hyphens"),
        pytest.param("GBP 184,300.50", id="amount"),
        pytest.param("what proves an address?", id="question mark"),
        pytest.param("€ 96.15", id="currency sign"),
    ],
)
def test_plain_text_stays_unchanged(
    query_cleanup_service: QueryCleanupService,
    text: str,
) -> None:
    cleaned = query_cleanup_service.clean(text=text)

    assert cleaned == text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("  address \t  proof \n", "address proof", id="whitespace"),
        pytest.param("address proof!!!", "address proof", id="exclamation marks"),
        pytest.param('"address proof"', "address proof", id="double quotes"),
        pytest.param("\u00abaddress proof\u00bb", "address proof", id="angle quotes"),
        pytest.param("\u201caddress proof\u201d", "address proof", id="curly quotes"),
        pytest.param("address proof 🏠", "address proof", id="emoji"),
        pytest.param("proof 👍🏽 of 👨‍👩‍👧 address ❤️", "proof of address", id="emoji sequences"),
        pytest.param("address proof???", "address proof?", id="repeated question marks"),
        pytest.param("address...proof", "address.proof", id="repeated full stops"),
        pytest.param(
            "\uff2e\uff45\uff56\uff49\uff53\uff37\uff45\uff41\uff4c\uff54\uff48",
            "NevisWealth",
            id="full-width letters",
        ),
        pytest.param("address\u200bproof", "addressproof", id="zero-width space"),
        pytest.param("u\u0308ber", "über", id="combining accent is composed"),
    ],
)
def test_noise_around_the_words_is_removed(
    query_cleanup_service: QueryCleanupService,
    text: str,
    expected: str,
) -> None:
    cleaned = query_cleanup_service.clean(text=text)

    assert cleaned == expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("🏠", id="emoji only"),
        pytest.param('!!! ""', id="punctuation only"),
    ],
)
def test_nothing_searchable_leaves_an_empty_string(
    query_cleanup_service: QueryCleanupService,
    text: str,
) -> None:
    cleaned = query_cleanup_service.clean(text=text)

    assert cleaned == ""
