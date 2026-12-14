"""Pure cleanup of the search text before any retriever or model reads it."""

import re
import unicodedata
from dataclasses import dataclass

from search_api.core.shared.field_types import SearchText
from search_api.foundation.service import Service

# Emoji and other pictographs (So, Sk), invisible format characters such as the emoji joiner
# and variation selectors (Cf, Mn below), control characters (Cc), and private or unassigned
# code points (Co, Cn). They carry no search meaning.
DROPPED_CATEGORIES = frozenset({"So", "Sk", "Cf", "Co", "Cn"})
VARIATION_SELECTORS = re.compile("[\\ufe00-\\ufe0f]")
# Exclamation marks and double or angle quotes lower the reranker score of a correct match
# (measured: "address proof" 0.23, "address proof!" 0.09, '"address proof"' 0.13). The
# apostrophe stays: it belongs to names such as O'Brien.
# ! and inverted !, ", angle quotes << >> < >, curly double quotes, low double quotes.
DROPPED_PUNCTUATION = re.compile('[!\u00a1"\u00ab\u00bb\u2039\u203a\u201c\u201d\u201e\u201f]')
# "???" -> "?", "--" -> "-". A run of one punctuation mark means no more than one mark.
REPEATED_PUNCTUATION = re.compile(r"([^\w\s])\1+")
WHITESPACE = re.compile(r"\s+")


@dataclass(kw_only=True, slots=True)
class QueryCleanupService(Service):
    """Normalize what a user may type around the words of a query.

    Steps: Unicode NFKC (full-width letters and ligatures become plain ones), drop emoji,
    invisible and control characters, drop exclamation marks and double quotes, collapse
    repeated punctuation, and collapse whitespace. Plain text stays unchanged, including
    case, accents, emails (`@ . - _`), commas, full stops, and question marks. Pure: no I/O.

    Example:
        `'  "address   proof"!!! '` plus an emoji -> `"address proof"`.
        Full-width `Nevis` -> plain `Nevis`. An emoji alone -> `""` (nothing left to search).
    """

    def clean(self, *, text: SearchText) -> SearchText:
        """Return the cleaned query text; an empty string means nothing searchable remains."""
        normalized = unicodedata.normalize("NFKC", text)
        visible = "".join(
            " " if unicodedata.category(character) == "Cc" else character
            for character in normalized
            if unicodedata.category(character) not in DROPPED_CATEGORIES
        )
        visible = VARIATION_SELECTORS.sub("", visible)
        without_noise = DROPPED_PUNCTUATION.sub(" ", visible)
        collapsed = REPEATED_PUNCTUATION.sub(r"\1", without_noise)
        return WHITESPACE.sub(" ", collapsed).strip()
