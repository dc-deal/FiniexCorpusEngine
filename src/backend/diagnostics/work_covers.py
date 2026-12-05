"""A work's cover for the sources list (the operator's 89.a, 5 Dec 2026): a thumbnail at the start of its row, large under the
pointer. The core makes it (`backend.search.covers.cover`), once per version of the file, from an EPUB's named cover or first
image, or a PDF's first page, and keeps it among the pipeline's local files. This module only finds a work's file the way the
other routes do: a licensed EPUB by the librarian's key or its catalog entry's file, a PDF by its export or catalog entry. A
licensed cover is a picture of a held work and never leaves this machine: an app started with --public-only serves none.
"""

from pathlib import Path

from backend.diagnostics import epub_works
from backend.diagnostics.readings import Readings
from backend.search import covers


def file_of(store: Readings, knowledge_base: str, work_id: str) -> Path | None:
    """The file a work's cover is made from, where it is on this machine: a licensed EPUB by the key the list names it by or by
    its catalog entry's file, else the PDF its export or its catalog entry names; None for a web page, a source file, or a
    file not here."""
    if knowledge_base == 'licensed':
        epubs = epub_works.epubs()
        if work_id in epubs:
            return epubs[work_id]
        entry = next((one for one in store.unread_entries() if one.id == work_id), None)
        if entry is not None and (entry.file or '').lower().endswith('.epub'):
            return next((path for path in epubs.values() if path.name == entry.file), None)
    found = store.work(work_id) or store.entry_work(work_id)
    if not found or not found.get('pdf'):
        return None
    path = store.pdf_of(found)
    return path if path.exists() else None


def cover_of(store: Readings, knowledge_base: str, work_id: str) -> Path | None:
    """A work's cover as the core makes it, a small JPEG; None where it has no file here or its file holds no picture."""
    path = file_of(store, knowledge_base, work_id)
    return covers.cover(path) if path is not None else None
