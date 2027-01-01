"""One module per public source. Each writes a small extract that is kept in the repository."""
from __future__ import annotations

import re


# e-mail addresses and telephone numbers that turn up inside public files; nobody's contact details are kept
CONTACT = re.compile(r"(?:mailto:\s*)?[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"
                     r"|(?<![\w.-])(?:\+?1[-. ])?(?:\([2-9]\d{2}\)\s?\d{3}[-. ]|[2-9]\d{2}([-.])[2-9]\d{2}\1)\d{4}(?![\w-])")


def no_contacts(text):
    """The text without e-mail addresses and telephone numbers; anything that is not text is returned as it is."""
    return CONTACT.sub("[removed]", text) if isinstance(text, str) else text


class CutShort(RuntimeError):
    """A new copy holds clearly less than the last one, so the last one stays."""


def whole(rows: int, before: int, share: float) -> None:
    """A download that broke off, or a page that was rebuilt, shows as a list that shrank. Below `share` of the last copy it is refused."""
    if rows < before * share:
        raise CutShort(f"the new copy holds {rows} rows against {before} before; the old one is kept")


def held(path) -> int:
    """How many rows the present extract has."""
    if not path.exists():
        return 0
    import pyarrow.parquet as pq
    return pq.ParquetFile(path).metadata.num_rows
