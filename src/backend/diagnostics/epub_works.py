"""The licensed EPUB works (decision 123.a, the operator's P1.a, 18 Nov), shown as the free HTML works are: an outline by
heading and each section's text, with its images where its marks stand.

The core cuts an EPUB into sections (`epub_sections.load_epub_sections`), and the librarian serves them as pages `s1`, `s2`, …
with the route `epub, parsed by section` (`search_server.epub_pages`); this module reads them the same way, so a section's
label here is the one a search hit names. The marks the provenance list records are stripped from every text, as the
librarian strips them. An image is read from the EPUB's own zip by its path inside it, never extracted.

Only the licensed knowledge base has EPUB works, and only a licensed route reaches this module: an app started with
--public-only answers them 404 before anything here runs (81.a). Cutting an EPUB takes up to about 5 s, so each one is cut
once and kept while its file is unchanged; the app's warm-up cuts them all ahead (`warm`).
"""

import json
import mimetypes
import re
import threading
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, PrivateAttr

from backend.diagnostics import stamps
from backend.diagnostics.html_works import HtmlChunk, HtmlNode, connect, holding, lines_placed, outline_of, placed
from backend.diagnostics.ladder_types import Ladder, PageLadder
from backend.diagnostics.work_editions import Editions
from backend.diagnostics.readings import KnowledgeBase
from backend.ingestion.clean_sections.epub_sections import IMAGE_MARK, load_epub_sections
from backend.search import search_server

ROUTE = search_server.EPUB_ROUTE


class EpubImage(BaseModel):
    """One image where its mark stands: its path inside the EPUB, its alt text, and whether it stands inside a line of text (an
    inline formula, most often) or on its own."""

    href: str
    alt: str
    inline: bool


class EpubPart(BaseModel):
    """A section's text in its order: a run of text, or an image where its mark stood."""

    kind: Literal['text', 'image']
    text: str | None = None
    image: EpubImage | None = None


class EpubLink(BaseModel):
    """Where a link inside the book leads (88.a): the section, as the librarian labels it, and the block within it, in the
    core's order of the section's blocks."""

    label: str
    block: int


class EpubRun(BaseModel):
    """A run of a line's text in one style (83.a): none, bold, italic, sup, sub or code, as the book sets it; a formula the
    publisher keeps as MathML (84.a), its bare LaTeX, in the line or displayed; or an image where its mark stands, inline in
    the line. Text only, never the book's markup: the view builds its elements from it. A run inside a link into the book
    names where it leads, and a note's mark its note's text (88.a); a link to the web is no link here."""

    text: str | None = None
    style: Literal['bold', 'italic', 'sup', 'sub', 'code', 'math'] | None = None
    image: EpubImage | None = None
    display: bool | None = None  # a formula's: displayed, set apart from the line (`\[ … \]`), rather than in it (`\( … \)`)
    link: EpubLink | None = None
    note: str | None = None  # a note's mark's: the note's text, cut by the core at 1,000 characters
    # a formula's: read from its image by two local readers and confirmed, by their agreement or the formula judge (84.a
    # step 2), where the book keeps no MathML; None for the publisher's own
    read: bool | None = None


STYLES = ('bold', 'italic', 'sup', 'sub', 'code', 'math')
# a formula as the core delimits it, as a PDF page's reading writes it: `\( … \)` in the line, `\[ … \]` displayed
DELIMITED = re.compile(r'\\\((?P<inline>.*?)\\\)|\\\[(?P<display>.*?)\\\]', re.S)


class EpubCell(BaseModel):
    """A table cell: its runs, whether it heads its column, and how many columns and rows it spans (loader 4); an empty one
    is kept, so the grid stands."""

    runs: list[EpubRun]
    header: bool = False
    colspan: int = 1
    rowspan: int = 1


class EpubLine(BaseModel):
    """One block of the section, one line of its text (the core's `blocks`): its kind, its runs, a row's cells; an image
    standing alone where a line holds nothing but its mark; a list item's own list, the items of a list inside it."""

    kind: Literal['paragraph', 'list_item', 'row', 'quote', 'code', 'caption', 'term', 'definition', 'image']
    runs: list[EpubRun] = []
    cells: list[EpubCell] | None = None
    image: EpubImage | None = None
    # a list item's: the items of the list inside it, in their order, and whether that list is numbered (loader 4: the
    # core's `level`, served as the nesting it stands for, so the view sets nested lists as a browser does)
    items: list['EpubLine'] | None = None
    items_numbered: bool | None = None
    # its place among the section's blocks in the core's order, which a link into the book names (88.a)
    block: int | None = None
    # the chunks that hold it (86.a), by their numbers: where its place in the section's indexed text meets theirs; [] where
    # none does, None where the search holds no chunk of the section
    chunks: list[int] | None = None
    _text: str = PrivateAttr(default='')

    @classmethod
    def standing_for(cls, text: str, **fields) -> 'EpubLine':
        """A line with the line of the section's text it stands for, image marks and all, kept to place it among the
        chunks (86.a) and never served."""
        line = cls(**fields)
        line._text = text
        return line

    @property
    def source_text(self) -> str:
        return self._text


class EpubGroup(BaseModel):
    """What the view sets as one: a paragraph, a quote, a caption or an image of one line; a code block of its lines;
    the list a run of list items stands in, numbered where its list is; the table a run of rows makes; the term list a run
    of terms and definitions makes."""

    kind: Literal['paragraph', 'quote', 'code', 'caption', 'image', 'list', 'table', 'terms']
    lines: list[EpubLine]
    numbered: bool | None = None  # a list's: an ordered one
    # the chunks that hold any of its lines (86.a), for a group the view draws as one element: a paragraph, a code block
    chunks: list[int] | None = None


class EpubSectionRow(BaseModel):
    label: str
    heading_path: str
    characters: int  # the section's text without its image marks
    images: int


class EpubWork(BaseModel):
    knowledge_base: KnowledgeBase = 'licensed'
    source_id: str  # the librarian's work key: the legacy work's key where the EPUB serves it, else the file's stem
    title: str
    file: str
    licence: str | None = None  # the local licensed catalog's, as the sources list shows it; None where it lists no entry
    language: str | None = None  # the language of its text, ISO 639-1, as its catalog names it (#11)
    route: str = ROUTE
    sections: int = 0
    images: int = 0
    outline: list[HtmlNode] = []
    rows: list[EpubSectionRow] = []
    # how far it is refined (U1.a), and its work's editions where it is held in more than one (E1.a); the app sets both
    ladder: Ladder | None = None
    editions: Editions | None = None


class EpubSection(BaseModel):
    knowledge_base: KnowledgeBase = 'licensed'
    source_id: str
    work_title: str
    label: str
    heading_path: str
    place: str | None  # where it stands in the EPUB, `<document>#<anchor>`
    parts: list[EpubPart]
    # the section in its typed blocks, gathered for the readable view (83.a); None where the core gave none
    blocks: list[EpubGroup] | None = None
    # the formulas it sets from the publisher's MathML (84.a), each checked by a round trip before it is served, and those read
    # from their images and confirmed (84.a step 2); the core's counts
    formulas: int | None = None
    formulas_read: int | None = None
    # what the search holds of it (83.a's addendum): its chunks in the private index, placed in its text as indexed, and that
    # text's length; why there are none where the index cannot say. Set by the app, beside the ladder
    chunks: list[HtmlChunk] | None = None
    indexed_characters: int | None = None
    not_found: int | None = None  # chunks not found in that text; None where there are no chunks
    chunks_why_not: str | None = None
    previous: str | None
    next: str | None
    # the section's own coverage ladder (V2.a), which the app sets from the search; None where it has not
    ladder: PageLadder | None = None


@dataclass
class Cut:
    """One section as the librarian serves it: its label, heading path, place, text with its marks, and its images."""

    label: str
    heading_path: str
    place: str | None
    text: str
    images: list[EpubImage]
    blocks: list[EpubGroup] | None = None
    formulas: int = 0
    formulas_read: int = 0


_cut: dict[tuple[str, stamps.Stamp | None], list[Cut]] = {}
_lock = threading.Lock()
_warming = threading.Lock()


def epubs() -> dict[str, Path]:
    """The licensed EPUB works, by the librarian's key: never a stand-in (`search_server.licensed_epubs`)."""
    return search_server.licensed_epubs(search_server.legacy_keys())


def label_of(ordinal: int) -> str:
    return f's{ordinal + 1}'


def cut(key: str, path: Path) -> list[Cut]:
    """The EPUB's sections as the librarian serves them, in reading order: a section left empty once the provenance marks
    are stripped is not served there, so not here either. Kept while the file is unchanged: its modification time and size."""
    stamp = (str(path), stamps.stamp(path))
    with _lock:
        if stamp in _cut:
            return _cut[stamp]
    marks = search_server.stamps()
    sections = []
    for item in load_epub_sections(path, key, with_blocks=True):
        text = search_server.strip_stamps(item.section.text, marks)
        if not text.strip():
            continue
        place = item.section.url.split('/', 1)[1] if item.section.url and '/' in item.section.url else item.section.url
        images = [EpubImage(href=image.href, alt=image.alt, inline=image.inline) for image in item.images]
        sections.append(Cut(label_of(item.section.ordinal), ' > '.join(item.section.heading_path), place, text, images,
                            blocks_of(item.section.blocks, images, marks), item.formulas, item.formulas_read))
    with _lock:
        _cut[stamp] = sections
    return sections


def counted(path: Path) -> int | None:
    """The sections of an EPUB already cut, None while it is not: the sources list never waits for a cut."""
    found = stamps.stamp(path)
    if found is None:
        return None
    stamp = (str(path), found)
    with _lock:
        found = _cut.get(stamp)
    return len(found) if found is not None else None


def cut_all(works: dict[str, Path] | None = None) -> None:
    """Cut every EPUB ahead, one after another, so the sources list counts their sections."""
    for key, path in (works if works is not None else epubs()).items():
        cut(key, path)


@contextmanager
def held() -> Iterator[bool]:
    """The one hold on cutting ahead, taken where it is free: while the start's warm-up holds it, a list's own call to cut
    the EPUBs ahead (`warm`) leaves them to the warm-up rather than cut beside it. Yields whether this hold has it."""
    got = _warming.acquire(blocking=False)
    try:
        yield got
    finally:
        if got:
            _warming.release()


def warm(works: dict[str, Path] | None = None) -> None:
    """Cut every EPUB ahead, one after another, so the sources list counts their sections; one warm-up at a time."""
    with held() as got:
        if got:
            cut_all(works)


def warm_in_background() -> None:
    threading.Thread(target=warm, name='warm-epubs', daemon=True).start()


def work(key: str, title: str) -> EpubWork | None:
    """One EPUB work whole: its outline by heading and its sections in reading order. None where there is no such work."""
    path = epubs().get(key)
    if path is None:
        return None
    sections = cut(key, path)
    ordinals = [int(section.label[1:]) - 1 for section in sections]
    outline = outline_of(title, [(ordinal, section.heading_path or title) for ordinal, section in zip(ordinals, sections)], {})
    return EpubWork(source_id=key, title=title, file=path.name, sections=len(sections),
                    images=sum(len(section.images) for section in sections), outline=outline,
                    rows=[EpubSectionRow(label=section.label, heading_path=section.heading_path,
                                         characters=len(section.text.replace(IMAGE_MARK, '')), images=len(section.images))
                          for section in sections])


def parts_of(text: str, images: list[EpubImage]) -> list[EpubPart]:
    """The text in runs, each image where its mark stands: the n-th mark is the n-th image. A mark without an image (a file
    the core could not name) stays out rather than stand as a broken image."""
    parts: list[EpubPart] = []
    runs = text.split(IMAGE_MARK)
    for at, run in enumerate(runs):
        if run:
            parts.append(EpubPart(kind='text', text=run))
        if at < len(runs) - 1 and at < len(images):
            parts.append(EpubPart(kind='image', image=images[at]))
    return parts


def math_runs(text: str, read: bool = False) -> list[EpubRun]:
    """A math run's formulas (84.a), one run each: its LaTeX without the core's delimiters, whether it stands displayed, and
    whether it was read from its image (84.a step 2). Two formulas the core joined, standing side by side, part again; a run
    of style math that holds anything beside its formulas is served as the text it is, never typeset."""
    found = list(DELIMITED.finditer(text))
    if not found or DELIMITED.sub('', text).strip():
        return [EpubRun(text=text)]
    return [EpubRun(text=(one['display'] if one['display'] is not None else one['inline']).strip(), style='math',
                    display=one['display'] is not None, read=True if read else None) for one in found]


def link_of(link: object) -> EpubLink | None:
    """A run's link as the core names it (88.a), `{'label': 's12', 'block': 3}`; None for anything else, so a link the view
    cannot follow is plain text."""
    if not isinstance(link, dict) or not isinstance(link.get('label'), str) or not isinstance(link.get('block'), int):
        return None
    return EpubLink(label=link['label'], block=link['block'])


def runs_of(runs: list[dict], images: Iterator[EpubImage]) -> list[EpubRun]:
    """A line's runs, each split where an image's mark stands and the image set there, the next of the section's images;
    a mark without an image stays out, as in the parts. NUL is never served, as the text's is not. A style the view does not
    know yet is served as plain text, so a new one in the core never fails a section (84.a: one did, 5 Dec)."""
    out: list[EpubRun] = []
    for run in runs:
        style = run.get('style') if run.get('style') in STYLES else None
        link, note = link_of(run.get('link')), run.get('note')
        pieces = str(run.get('text') or '').replace('\x00', '').split(IMAGE_MARK)
        for at, piece in enumerate(pieces):
            if piece:
                out.extend(math_runs(piece, bool(run.get('read'))) if style == 'math' else [
                    EpubRun(text=piece, style=style, link=link, note=str(note) if link and note else None)])
            if at < len(pieces) - 1 and (image := next(images, None)) is not None:
                out.append(EpubRun(image=image))
    return out


def line_of(block: dict, images: Iterator[EpubImage]) -> EpubLine:
    text = str(block.get('text') or '')
    if block.get('kind') == 'row':
        return EpubLine.standing_for(text, kind='row', cells=[
            EpubCell(runs=runs_of(cell.get('runs') or [], images), header=bool(cell.get('header')),
                     colspan=int(cell.get('colspan') or 1), rowspan=int(cell.get('rowspan') or 1))
            for cell in block.get('cells') or []])
    runs = runs_of(block.get('runs') or [], images)
    # a line that holds nothing but an image's mark is the image, standing alone
    if text.strip() == IMAGE_MARK and len(runs) == 1 and runs[0].image is not None:
        return EpubLine.standing_for(text, kind='image', image=runs[0].image)
    kind = block.get('kind') if block.get('kind') in ('paragraph', 'list_item', 'quote', 'code', 'caption', 'term', 'definition') else 'paragraph'
    return EpubLine.standing_for(text, kind=kind, runs=runs)


GATHERED = {'row': 'table', 'term': 'terms', 'definition': 'terms', 'code': 'code'}


def blocks_of(blocks: list[dict] | None, images: list[EpubImage], marks: list[str]) -> list[EpubGroup] | None:
    """A section's blocks for the readable view (83.a): each image set at its mark, in the section's order, before a line
    the provenance list marks is dropped (as the text drops it, so the n-th mark stays the n-th image); then consecutive list
    items gathered into one list, numbered or not, rows into one table, terms and definitions into one term list, code lines
    into one block. A deeper list item (the core's `level`, loader 4) stands in the list inside the nearest item above its
    depth, numbered or not by its own list, so a run of unnumbered sub-items never breaks the numbered list around it; an
    item deeper than any open one stands where an item of its list would. None where the core gave no blocks."""
    if blocks is None:
        return None
    queue = iter(images)
    groups: list[EpubGroup] = []
    open_items: list[tuple[int, EpubLine]] = []  # the last list's items a deeper one may stand under, by their depth
    for index, block in enumerate(blocks):
        line = line_of(block, queue)
        line.block = index  # its place in the core's order, counted before a stamped line drops, as a link names it
        text = str(block.get('text') or '')
        if marks and any(mark in text.lower() for mark in marks):
            continue
        if line.kind == 'list_item':
            level, numbered = max(1, int(block.get('level') or 1)), bool(block.get('numbered'))
            in_list = bool(open_items) and groups[-1].kind == 'list'
            parent = next((item for depth, item in reversed(open_items) if depth < level), None) if in_list else None
            if parent is not None:
                if parent.items is None:
                    parent.items, parent.items_numbered = [], numbered
                parent.items.append(line)
            elif in_list and groups[-1].numbered == numbered:
                groups[-1].lines.append(line)
            else:
                groups.append(EpubGroup(kind='list', lines=[line], numbered=numbered))
                open_items = []
            open_items = [(depth, item) for depth, item in open_items if depth < level] + [(level, line)]
            continue
        open_items = []
        gathered = GATHERED.get(line.kind)
        last = groups[-1] if groups else None
        if gathered and last is not None and last.kind == gathered:
            last.lines.append(line)
        else:
            groups.append(EpubGroup(kind=gathered or line.kind, lines=[line]))
    return groups


def walked(lines: list[EpubLine]) -> Iterator[EpubLine]:
    """Lines in the section's order: each list item, then the items of the list inside it."""
    for line in lines:
        yield line
        if line.items:
            yield from walked(line.items)


def covered(groups: list[EpubGroup] | None, text: str, chunks: list[HtmlChunk]) -> list[EpubGroup] | None:
    """A section's blocks with the chunks that hold each line (86.a), so the view can outline a chunk's blocks and a block's
    chunks: a line's place in the section's indexed text (`lines_placed`) met by a chunk's place there (`holding`), a group
    the view draws as one element held by every chunk that holds one of its lines. New groups and lines: the cut's, kept
    while the file is unchanged, stay as they are."""
    if groups is None:
        return None
    lines = [line for group in groups for line in walked(group.lines)]
    held = iter([holding(chunks, place) for place in lines_placed([line.source_text for line in lines], text)])

    # in the order walked: a line's own chunks first, then its list's items
    def copied(lines: list[EpubLine]) -> list[EpubLine]:
        out = []
        for line in lines:
            mine = next(held)
            out.append(line.model_copy(update={'chunks': mine, 'items': copied(line.items) if line.items else line.items}))
        return out

    out: list[EpubGroup] = []
    for group in groups:
        mine = copied(group.lines)
        out.append(group.model_copy(update={'lines': mine,
                                            'chunks': sorted({number for line in walked(mine) for number in line.chunks or []})}))
    return out


def section(key: str, label: str, title: str) -> EpubSection | None:
    """One section of an EPUB work by its label, as the librarian names it; None where there is no such work or section."""
    path = epubs().get(key)
    if path is None:
        return None
    sections = cut(key, path)
    at = next((at for at, one in enumerate(sections) if one.label == label), None)
    if at is None:
        return None
    one = sections[at]
    return EpubSection(source_id=key, work_title=title, label=one.label, heading_path=one.heading_path, place=one.place,
                       parts=parts_of(one.text, one.images), blocks=one.blocks, formulas=one.formulas, formulas_read=one.formulas_read,
                       previous=sections[at - 1].label if at > 0 else None,
                       next=sections[at + 1].label if at + 1 < len(sections) else None)


def index_section_id(key: str, label: str) -> str:
    """A section's name in the licensed private index (#8): `<work key>:<ordinal>`, its ordinal its position from 0."""
    return f'{key}:{int(label[1:]) - 1:04d}'


def section_chunks(key: str, label: str, database: Path) -> tuple[list[HtmlChunk], str, int] | None:
    """An EPUB section's chunks in the private index, in order, each placed in the section's text as indexed by its text (the
    HTML sections' rule), with that text and how many were not found in it; None where the index is not built
    here or holds no such section. Asked for by work and section, as the HTML sections' are: the index's `chunks_by_source`
    serves it, where the section alone scans every chunk of the index (10.5 s a section against 0.1 s, 5 Dec)."""
    connection = connect(database)
    if connection is None:
        return None
    section_id = index_section_id(key, label)
    with connection:
        row = connection.execute('select text from sections where id = ?', (section_id,)).fetchone()
        rows = connection.execute('select id, text, metadata from chunks where source_id = ? and section_id = ? order by id',
                                  (key, section_id)).fetchall()
    connection.close()
    if row is None:
        return None
    text = row[0] or ''
    places = placed(text, [chunk_text for _, chunk_text, _ in rows])
    chunks = [HtmlChunk(id=chunk_id, number=number, text=chunk_text, start=start, end=end, overlap=overlap,
                        tokens=(json.loads(metadata or '{}') or {}).get('tokens'))
              for number, ((chunk_id, chunk_text, metadata), (start, end, overlap)) in enumerate(zip(rows, places), 1)]
    return chunks, text, sum(1 for chunk in chunks if chunk.start is None)


def image(key: str, href: str) -> tuple[bytes, str] | None:
    """An image of an EPUB work by its path inside the EPUB, with its content type from its extension; None where the work
    has no such image. Only a path one of its sections names is read, never any other file of the zip."""
    path = epubs().get(key)
    if path is None or not any(one.href == href for section in cut(key, path) for one in section.images):
        return None
    with zipfile.ZipFile(path) as archive:
        try:
            data = archive.read(href)
        except KeyError:
            return None
    return data, mimetypes.guess_type(href)[0] or 'application/octet-stream'
