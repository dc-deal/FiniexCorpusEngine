"""A private index rebuilt without a reader ever seeing it half written (1.a, the operator, 5 Dec 2026).

`licensed_index` used to write the index's SQLite file in place for the whole run, minutes long, while the view and the
librarian read it from their containers. SQLite's locks do not hold across the bind mount between this machine and a
container, so a reader caught pages mid-write: "attempt to write a readonly database", "database disk image is malformed"
(line 2 saw both on 5 Dec, a test once). The run now writes a copy made with SQLite's own backup and puts it in place at the
end, all at once (`swap`); a reader sees the old index whole until then, and the new one whole after.

While a run writes, a marker stands beside the index (`rebuilding.json`: since when, which works), so a view can say that
the index is being rebuilt; a marker older than `STALE_AFTER` is a run that died, and says nothing.
"""

import json
import os
import sqlite3
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

MARKER = 'rebuilding.json'
STALE_AFTER = timedelta(hours=12)
WRITING_SUFFIX = '.writing'


def begin(directory: Path, works: list[str]) -> Path:
    """The marker that a run writes the index now; removed by `end`."""
    marker = directory / MARKER
    directory.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps({'since': datetime.now(UTC).isoformat(timespec='seconds'), 'works': works}),
                      encoding='utf-8')
    return marker


def end(marker: Path) -> None:
    marker.unlink(missing_ok=True)


def rebuilding(directory: Path, now: datetime | None = None) -> dict | None:
    """Whether the index in `directory` is being rebuilt: the marker's `since` and `works`; None where no run writes it,
    or where the marker is older than `STALE_AFTER` (a run that died left it)."""
    try:
        marker = json.loads((directory / MARKER).read_text(encoding='utf-8'))
        since = datetime.fromisoformat(marker['since'])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return None if (now or datetime.now(UTC)) - since > STALE_AFTER else marker


def writable_copy(database: Path) -> Path:
    """A copy of the index's database to write into, made by SQLite's backup (consistent even while it is read); an empty
    one where there is no index yet."""
    copy = database.with_name(database.name + WRITING_SUFFIX)
    copy.unlink(missing_ok=True)
    if database.exists():
        source, target = sqlite3.connect(f'file:{database.as_posix()}?mode=ro', uri=True), sqlite3.connect(copy)
        try:
            source.backup(target)
        finally:
            source.close()
            target.close()
    return copy


def swap(copy: Path, database: Path, attempts: int = 40, pause: float = 0.5) -> None:
    """The written copy in the database's place, at once. A reader holding the file open on Windows makes the replace fail
    for a moment, so it is tried again; where it never succeeds, the copy is written into the database by SQLite's backup,
    which a reader may catch for those few seconds only, never for a run's minutes."""
    for _ in range(attempts):
        try:
            os.replace(copy, database)
            return
        except PermissionError:
            time.sleep(pause)
    source, target = sqlite3.connect(copy), sqlite3.connect(database)
    try:
        source.backup(target)
    finally:
        source.close()
        target.close()
    copy.unlink(missing_ok=True)
