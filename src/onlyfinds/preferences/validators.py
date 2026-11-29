"""Input sanitization for free-text preferences (trust boundary before any LLM call)."""

import re

CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f​-‏ -‮﻿]")
DELIMITER = re.compile(r"</?\s*user_text\s*>", re.I)  # user text must not close or reopen the prompt's data tag


def sanitize(text: str, max_chars: int) -> str:
    """Strip control/zero-width chars and delimiter tags, collapse whitespace; raise ValueError if empty/too long."""
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    clean = " ".join(DELIMITER.sub(" ", CONTROL.sub(" ", text)).split())
    if not clean:
        raise ValueError("text is empty")
    if len(clean) > max_chars:
        raise ValueError(f"text has {len(clean)} characters; limit is {max_chars}")
    return clean
