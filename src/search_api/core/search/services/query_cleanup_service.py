"""Pure cleanup of the search text before any retriever or model reads it."""

import re
import unicodedata
from dataclasses import dataclass

from search_api.core.shared.field_types import SearchText
from search_api.foundation.service import Service

# Drop pictographs, format characters, private and unassigned code points.
# Remove variation selectors separately so other combining marks survive.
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
    """Preserve names, accents and email addresses while removing query noise."""

    def clean(self, *, text: SearchText) -> SearchText:
        """Return an empty string when nothing searchable remains."""
        normalized = unicodedata.normalize("NFKC", text)
        visible = self._visible_text(text=normalized)
        without_noise = DROPPED_PUNCTUATION.sub(" ", visible)
        collapsed = REPEATED_PUNCTUATION.sub(r"\1", without_noise)
        return WHITESPACE.sub(" ", collapsed).strip()

    def _visible_text(self, *, text: str) -> str:
        characters = []
        for character in text:
            category = unicodedata.category(character)
            if category in DROPPED_CATEGORIES:
                continue
            # Control characters such as tabs separate words.
            characters.append(" " if category == "Cc" else character)
        return VARIATION_SELECTORS.sub("", "".join(characters))
