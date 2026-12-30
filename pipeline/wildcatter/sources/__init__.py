"""One module per public source. Each writes a small extract that is kept in the repository."""
from __future__ import annotations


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
