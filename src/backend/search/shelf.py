"""Every work on the shelf of both knowledge bases, and how far it is converted (decision 129.a, the operator, 2026-11-08).

One row per work: what the search serves of it, by route, counted from the very pages the search server builds
(`search_server.knowledge_bases`), so the shelf and the server can never disagree; beside that, what the cascade planned
for the reader, how many readings passed and why the others did not, why a passed reading is not served, and the files the
server does not serve at all, with the reason. Written into each knowledge base's store as a report, never into the
repository, since the licensed rows name private works. The diagnostics frontend shows it and computes nothing.

    python -m backend.search.shelf                  # both knowledge bases; about a minute, it builds every page
    python -m backend.search.shelf --public-only    # the free knowledge base alone
    python -m backend.search.shelf --milestone NAME # also a line in the corpus's history (X1.a), named this
"""

import argparse
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

from backend.configuration import data_paths
from backend.conversion.store.served_readings import TEXT_LAYER_WHY, text_layer_why

SHELF = 'shelf.json'  # in each knowledge base's store reports
# Every reason the serving rule knows, so none is dropped from the counts: a fixed list of six left the pages a person or an
# automated review rejected out of every total (18 Nov).
REASONS = tuple(TEXT_LAYER_WHY)
NOTHING_TO_QUOTE = 'nothing to quote on the page (an index, a picture)'
NO_NUMBERS = 'the legacy text has no PDF page numbers, so its readings cannot be matched page by page'
BESIDE_LEGACY = 'a stand-in file beside the legacy text of its work, which stands'
HELD = 'held back by the provenance list (send: false): never sent to a provider'
NO_ROUTE = 'no legacy text, and no route for this format yet'
# 5.a (the operator, 5 Dec 2026): a work's extent, words of what the search serves. A word is a run of letters or digits
# (an apostrophe or hyphen inside keeps it one); a formula's LaTeX, an image's mark and a reading's image markup are no words.
WORD = re.compile(r"[^\W_][\w'’-]*")
MATH = re.compile(r'\\\(.*?\\\)|\\\[.*?\\\]|\$\$.*?\$\$', re.S)
IMAGE_MARK = '⟦image⟧'  # the EPUB route's mark where an image stands (`epub_sections.IMAGE_MARK`)
MARKDOWN_IMAGE = re.compile(r'!\[[^\]]*\]\([^)]*\)')
# A printed page's marker in an EPUB (EPUB 3's pagebreak, or an id the export gives each page: page_xix, Page_177)
PAGE_MARKER = re.compile(r'''(?:epub:type|role)=["'][^"']*pagebreak|\bid=["']page[_-]?[ivxlcdm\d]+["']''', re.I)
MIN_PAGE_MARKERS = 10  # fewer stand for a few anchors, not for the printed pages
TAG = re.compile(r'<[a-zA-Z][^>]*>')


def words_of(text: str) -> int:
    return len(WORD.findall(MARKDOWN_IMAGE.sub(' ', MATH.sub(' ', text.replace(IMAGE_MARK, ' ')))))


def epub_printed_pages(path: Path) -> int | None:
    """The printed pages an EPUB marks (a print edition's page breaks, kept in many exports); None where it marks none."""
    if path.suffix.lower() != '.epub' or not path.exists():
        return None
    count = 0
    with zipfile.ZipFile(path) as book:
        for name in book.namelist():
            if name.endswith(('.xhtml', '.html', '.htm')):  # each tag once: one export marks a page both ways
                count += sum(1 for tag in TAG.findall(book.read(name).decode('utf-8', 'replace')) if PAGE_MARKER.search(tag))
    return count if count >= MIN_PAGE_MARKERS else None


_FACTS: dict | None = None  # the facts' cache, read once per build


def facts_of_pdf(path: Path) -> dict | None:
    """A PDF's free facts (`work_facts`), counted once per version of its file; None where it cannot be read."""
    global _FACTS
    from backend.conversion.reading import work_facts

    if _FACTS is None:
        _FACTS = work_facts.load_cache()
    before = (_FACTS.get(path.name) or {}).get('stamp')
    found = work_facts.facts_of(path, _FACTS)
    if (_FACTS.get(path.name) or {}).get('stamp') != before:  # counted anew: kept for the next build
        work_facts.save_cache(_FACTS)
    return found


def extent_of(served: list, pages: int | None, file_format: str, path: Path | None) -> dict | None:
    """A work's extent (5.a): the words of what the search serves; its pages (a PDF's, or the printed pages an EPUB marks)
    or else its sections; its images where they can be counted, an EPUB's images left as images. A PDF's figures are not
    counted: a drawn chart is no image in the file, so a count would miss the very figures it should show. None for a work
    nothing of which is served."""
    if not served:
        return None
    sectioned = file_format in ('epub', 'html', 'htm')
    printed = epub_printed_pages(path) if path is not None and file_format == 'epub' else None
    return {'words': sum(words_of(page.text) for page in served),
            'pages': pages if file_format == 'pdf' else printed,
            'pages_printed': printed is not None,
            'sections': len(served) if sectioned else None,
            'images': sum(page.text.count(IMAGE_MARK) for page in served) if file_format == 'epub' else None,
            'share': None}


def reading_counts(rows: dict[int, dict]) -> dict:
    """A file's readings: how many pages were read, how many passed, and why the others did not."""
    why = Counter(text_layer_why(row) for row in rows.values())
    return {'read': len(rows), 'passed': why[None], 'not_passed': {reason: why[reason] for reason in REASONS if why[reason]}}


def served_counts(pages: list) -> dict:
    from backend.search.search_server import route_kind

    return {'pages': len(pages), 'searchable': sum(page.searchable for page in pages),
            'from_readings': sum(1 for page in pages if page.reading_key),
            'by_route': dict(sorted(Counter(route_kind(page.route) for page in pages).items()))}


def page_count(path: Path) -> int | None:
    import pymupdf

    if path.suffix.lower() != '.pdf' or not path.exists():
        return None
    with pymupdf.open(path) as document:
        return document.page_count


def unplaced_reasons(rows: dict[int, dict], served: list, quoted: dict[int, str] | None, why: str | None) -> dict[str, int]:
    """Why passed readings are not served: the reason the whole file's readings cannot be placed, else per page; a count left
    unexplained is kept as such, so a gap between the shelf and the server shows instead of hiding."""
    passed = [number for number, row in rows.items() if text_layer_why(row) is None]
    placed = {int(page.pdf) for page in served if page.reading_key and page.pdf}
    left = [number for number in passed if number not in placed]
    if not left:
        return {}
    if why is not None:
        return {why: len(left)}
    empty = sum(1 for number in left if quoted is not None and not quoted.get(number, '').strip())
    reasons = {NOTHING_TO_QUOTE: empty, 'unexplained': len(left) - empty}
    return {reason: count for reason, count in reasons.items() if count}


def row_of(knowledge_base: str, work: str | None, title: str, source_id: str, file: str | None, file_format: str,
           pages: int | None, planned: int | None, rows: dict[int, dict], served: list, unplaced: dict[str, int],
           held: str | None = None, not_served: str | None = None, semantic: dict | None = None,
           path: Path | None = None) -> dict:
    counts = reading_counts(rows)
    return {'knowledge_base': knowledge_base, 'work': work, 'title': title, 'source_id': source_id, 'file': file,
            'format': file_format, 'pages': pages, 'planned': planned, **counts,
            'share_passed': round(counts['passed'] / planned, 4) if planned else None,
            'served': served_counts(served), 'unplaced': unplaced, 'held': held, 'not_served': not_served,
            # U1.a (20 Nov): the semantic level of a work's coverage ladder, its chunks in the vector index and the PDF pages
            # they cover; None where its base has no vector index (the private base until #8)
            'semantic': semantic,
            'extent': extent_of(served, pages, file_format, path),
            # 14.a (the operator, 5 Dec 2026): the free facts of a PDF, the pilot round's first step before a local read
            'facts': facts_of_pdf(path) if file_format == 'pdf' and path is not None else None}


def semantic_counts(index_db: Path | None = None) -> dict[str, dict]:
    """Per source of the vector index, its chunks and the PDF pages they cover, from the index's own database. Empty where
    no index was built on this machine."""
    import sqlite3

    index_db = index_db or data_paths.INDEX / 'knowledge.sqlite3'
    if not index_db.exists():
        return {}
    counts: dict[str, dict] = {}
    with sqlite3.connect(index_db) as db:
        for source_id, metadata in db.execute('SELECT source_id, metadata FROM chunks'):
            row = counts.setdefault(source_id, {'chunks': 0, 'pages': set()})
            row['chunks'] += 1
            page = json.loads(metadata or '{}').get('pdf_page')
            if page is not None:
                row['pages'].add(int(page))
    return {source: {'chunks': row['chunks'], 'pages': len(row['pages'])} for source, row in counts.items()}


def semantic_detail(index_db: Path | None = None) -> dict[str, dict]:
    """Per source of the vector index, its chunks by PDF page and by section (V2.a, 20 Nov: each page's and each section's
    own coverage ladder): {source_id: {'pages': {pdf_page: chunks}, 'sections': {section_id: chunks}}}. Empty without an
    index on this machine."""
    import sqlite3

    index_db = index_db or data_paths.INDEX / 'knowledge.sqlite3'
    if not index_db.exists():
        return {}
    detail: dict[str, dict] = {}
    with sqlite3.connect(index_db) as db:
        for source_id, section_id, metadata in db.execute('SELECT source_id, section_id, metadata FROM chunks'):
            row = detail.setdefault(source_id, {'pages': Counter(), 'sections': Counter()})
            page = json.loads(metadata or '{}').get('pdf_page')
            if page is not None:
                row['pages'][int(page)] += 1
            if section_id:
                row['sections'][section_id] += 1
    return {source: {'pages': dict(row['pages']), 'sections': dict(row['sections'])} for source, row in detail.items()}


def free_rows(pages: list, works: dict) -> list[dict]:
    """The free works: each PDF read page by page (every page planned), each HTML source by section."""
    from backend.conversion.store import reading_export
    from backend.search import search_server

    catalog = json.loads(search_server.CATALOG.read_text(encoding='utf-8'))['sources']
    keys = search_server.free_work_keys()
    rows = search_server.export_rows_by_file(search_server.EXPORT)
    by_work = defaultdict(list)
    for page in pages:
        by_work[page.work].append(page)
    out, semantic = [], semantic_counts()
    for source in catalog:
        path = data_paths.locate(source['files'][0]['path'])
        if source.get('format') == 'pdf':
            key, own = keys.get(path.name, source['id']), rows.get(path.name, {})
            quoted = reading_export.quoted_pages('free', path.name) if own and path.exists() else None
            out.append(row_of('free', key if key in works else None, source['title'], source['id'], path.name, 'pdf',
                              page_count(path), len(own) or None, own, by_work.get(key, []),
                              unplaced_reasons(own, by_work.get(key, []), quoted, None), semantic=semantic.get(source['id']),
                              path=path))
        else:
            key = source['id']
            out.append(row_of('free', key if key in works else None, source['title'], source['id'], None,
                              source.get('format', 'html'), None, None, {}, by_work.get(key, []), {},
                              semantic=semantic.get(source['id'])))
    return out


def licensed_rows(pages: list, works: dict) -> list[dict]:
    """The licensed works: each served work with its file in the archive, and every archive file no work serves."""
    from backend.conversion.reading import reading_cells, rollout
    from backend.conversion.store import reading_export
    from backend.search import search_server

    keys = search_server.legacy_keys()
    rows = search_server.export_rows_by_file(search_server.LICENSED_EXPORT)
    plan_path = rollout.FOLDER / 'plan.json'
    pages_planned: dict[str, set[int]] = defaultdict(set)
    for page in json.loads(plan_path.read_text(encoding='utf-8'))['order'] if plan_path.exists() else []:
        pages_planned[page['file']].add(page['pdf_page'])
    archive = {path.name: path for path in sorted(search_server.LICENSED_ARCHIVE.glob('*'))
               if path.suffix.lower() in ('.pdf', '.epub', '.html')}
    # a work the session takes whole plans the pages its list names (280.a): a scan every page, a work with a text layer its
    # structure pages (N5.a, 20 Nov); found 19 Nov, such a work's pages counted as read against nothing planned
    whole = reading_cells.DIRECT_PAGES['licensed']
    listed = json.loads(whole.read_text(encoding='utf-8')) if whole.exists() else {}
    added = set(listed.get('added_works', []))
    for page in listed.get('pages', []):
        if page['file'] in added:
            pages_planned[page['file']].add(page['pdf_page'])
    for page in listed.get('added_pages', []):  # pages a list names (27.a, Run D), planned as a whole work's are
        pages_planned[page['file']].add(page['pdf_page'])
    planned = Counter({file: len(numbers) for file, numbers in pages_planned.items()})
    new = search_server.new_licensed_pdfs(keys)
    # a stand-in serving its work whole (126.a): a PDF that may be sent, or an EPUB (22 Nov)
    standing_in = {**search_server.stand_ins(keys), **search_server.epub_stand_ins(keys)}
    by_work = defaultdict(list)
    for page in pages:
        by_work[page.work].append(page)
    out, used = [], set()
    semantic = semantic_counts(data_paths.LICENSED_INDEX / 'knowledge.sqlite3')  # the private index (#8), by work key

    def file_row(key: str | None, file: str, served: list, why: str | None = None, held: str | None = None,
                 not_served: str | None = None) -> dict:
        path, own = archive[file], rows.get(file, {})
        quoted = reading_export.quoted_pages('licensed', file) if own and why is None else None
        used.add(file)
        return row_of('licensed', key, Path(file).stem, Path(file).stem, file, path.suffix.lower().lstrip('.'), page_count(path),
                      planned.get(file) or None, own, served, unplaced_reasons(own, served, quoted, why), held, not_served,
                      semantic=semantic.get(key) if key else None, path=path)

    for key in sorted(works):
        served = by_work.get(key, [])
        if key in new or key in standing_in:
            file = (new.get(key) or standing_in[key]).name
            # a held new PDF is served from its text layer and still says it is held (the operator's 1.a, 24 Nov)
            out.append(file_row(key, file, served, held=None if reading_cells.may_send(file) else HELD))
            continue
        if getattr(works[key], 'code_language', None):  # a code work (#12): its files, each served as it is, none read
            row = row_of('licensed', key, works[key].title, key, None, 'code', len(served), None, {}, served, {},
                         semantic=semantic.get(key))
            out.append({**row, 'code_language': works[key].code_language, 'companion_of': works[key].companion_of})
            continue
        slug = keys.get(key, key)
        own = [name for name in (f'{slug}.pdf', f'{slug}.epub', f'{slug}.html') if name in archive]
        suffix = search_server.stand_in_rule()[0]
        alternates = [name for name in ((f'{slug}{suffix}.pdf', f'{slug}{suffix}.epub') if suffix else ()) if name in archive]
        numbered = any(page.pdf for page in served if not page.reading_key)
        if own:
            file = own[0]
            held = None if reading_cells.may_send(file) else HELD
            why = None if numbered or not rows.get(file) else NO_NUMBERS
            out.append(file_row(key, file, served, why, held))
        else:
            out.append(row_of('licensed', key, slug, slug, None, 'legacy markdown', None, None, {}, served, {},
                              semantic=semantic.get(key)))
        for file in alternates:  # read, perhaps, but its work's legacy text stands (or the file is held)
            held = None if reading_cells.may_send(file) else HELD
            # the work it stands in for, so a view shows one work with its stand-in, never two works (the operator, 20 Nov:
            # three works stood twice in the sources list)
            out.append({**file_row(None, file, [], BESIDE_LEGACY, held, BESIDE_LEGACY), 'stand_in_of': key})
    for file in sorted(set(archive) - used):  # a file no work serves: held back, or an EPUB with no legacy text yet
        held = HELD if not reading_cells.may_send(file) else None
        out.append(file_row(None, file, [], held=held, not_served=held or NO_ROUTE))
    from backend.search import editions

    return with_editions(out, editions.load(), editions.catalog())


def with_editions(rows: list[dict], families: dict[str, dict], entries: list[dict]) -> list[dict]:
    """A work's editions on its rows (E1.a, the operator, 20 Nov: one work, its editions a level under it, one served): every
    row of a family carries the family (`editions`: which edition is served, when and why it was chosen, each edition with its
    label, year and format), a kept edition the key of the served one (`kept_for`); a file that looks like another edition and
    is linked with none says so (`possible_edition_of`), for a person to decide. A row is matched by its work key or its
    file's stem, either: the list and the catalog name an edition by its stem, and a legacy work's row by its citation key
    (found by line 2, 20 Nov: the served lecture's row carried no family, its key being its legacy key)."""
    from backend.search import editions

    by_id = {entry['id']: entry for entry in entries}
    unlinked = editions.possible_editions(entries, families)
    out = []
    for row in rows:
        names = [name for name in (row['work'], Path(row['file']).stem if row.get('file') else None) if name]
        key = next((name for name in names if editions.family_of(name, families)), None)
        name = editions.family_of(key, families) if key else None
        if name:
            family = families[name]
            listed = sorted(family['editions'], key=lambda edition: (by_id.get(edition, {}).get('year') or 0, edition))
            row = {**row, 'editions': {'work': name, 'serves': family['serves'], 'chosen': family['chosen'], 'why': family['why'],
                                       'editions': [{'key': edition, 'label': editions.label(by_id.get(edition)),
                                                     'year': by_id.get(edition, {}).get('year'),
                                                     'format': by_id.get(edition, {}).get('format'),
                                                     'served': edition == family['serves']} for edition in listed]}}
            if key != family['serves']:
                row['kept_for'] = family['serves']
        if look_alike := next((name for name in names if name in unlinked), None):
            row = {**row, 'possible_edition_of': unlinked[look_alike]}
        out.append(row)
    return out


def build(public_only: bool = False) -> dict[str, dict]:
    """The shelf of each knowledge base the server gives out, from the pages it builds."""
    from backend.search import search_server

    bases = search_server.knowledge_bases(public_only)
    built = datetime.now(UTC).isoformat(timespec='seconds')
    shelves = {}
    for name, (pages, works) in bases.items():
        rows = free_rows(pages, works) if name == 'free' else licensed_rows(pages, works)
        shelves[name] = {'about': 'Every work of this knowledge base and how far it is converted (decision 129.a). Written by '
                                  'python -m backend.search.shelf; do not edit by hand.',
                         'knowledge_base': name, 'built_at': built, 'export_sha256': export_sha256(name), 'works': rows,
                         'totals': totals(rows)}
    return with_extents(shelves, series_of(search_server))


def series_of(search_server) -> dict[str, dict]:
    """Each series the catalogs name, by a row's source id (free) or its file's stem (licensed): its id, title and parts."""
    found: dict[str, dict] = {}
    for entry in json.loads(search_server.CATALOG.read_text(encoding='utf-8'))['sources']:
        if entry.get('series'):
            found[entry['id']] = entry['series']
    if data_paths.LICENSED_CATALOG.exists():
        for entry in json.loads(data_paths.LICENSED_CATALOG.read_text(encoding='utf-8'))['sources']:
            if entry.get('series') and entry.get('file'):
                found[Path(entry['file']).stem] = entry['series']
    return found


def with_extents(shelves: dict[str, dict], series: dict[str, dict]) -> dict[str, dict]:
    """Each base's series with their extents summed over their works (5.a: a group's bar as a work's), and every extent's
    share of the largest one shown, a work's or a series', over every base built, so no bar runs past its end."""
    for shelf in shelves.values():
        groups: dict[str, dict] = {}
        for row in shelf['works']:
            part = series.get(row['source_id']) or series.get(Path(row['file']).stem if row.get('file') else '')
            if not part or not row.get('extent'):
                continue
            group = groups.setdefault(part['id'], {'title': part.get('title'), 'works': 0, 'words': 0, 'pages': 0,
                                                   'sections': 0, 'images': None, 'share': None})
            group['works'] += 1
            for field in ('words', 'pages', 'sections'):
                group[field] += row['extent'][field] or 0
            if row['extent']['images'] is not None:  # a series counts images only where a part does (line 2, 5 Dec)
                group['images'] = (group['images'] or 0) + row['extent']['images']
        shelf['series'] = groups
    extents = [row['extent'] for shelf in shelves.values() for row in shelf['works'] if row.get('extent')]
    extents += [group for shelf in shelves.values() for group in shelf['series'].values()]
    largest = max((extent['words'] for extent in extents), default=0)
    for extent in extents:
        extent['share'] = round(extent['words'] / largest, 4) if largest else None
    for shelf in shelves.values():
        shelf['largest_words'] = largest
    return shelves


def export_sha256(knowledge_base: str) -> str | None:
    """The sha256 of the export index the shelf was built from, so a view can tell a shelf of another export from its own
    (asked by line 2, 2026-11-09: an uncommitted free export and a committed one disagreed for a morning). None: no export."""
    import hashlib

    from backend.search import search_server

    index = (search_server.EXPORT if knowledge_base == 'free' else search_server.LICENSED_EXPORT) / 'index.json'
    return hashlib.sha256(index.read_bytes()).hexdigest() if index.exists() else None


def totals(rows: list[dict]) -> dict:
    total = Counter()
    for row in rows:
        total['works'] += 1
        total['kept_editions'] += 1 if row.get('kept_for') else 0  # E1.a: a work's other edition, kept and not searched
        total['planned'] += row['planned'] or 0
        total['read'] += row['read']
        total['passed'] += row['passed']
        total['served'] += row['served']['pages']
        total['served_from_readings'] += row['served']['from_readings']
        for reason, count in row['not_passed'].items():
            total[reason] += count
        total['unplaced'] += sum(row['unplaced'].values())
    found = dict(total)
    if found.get('planned'):  # X1.a: the shares the view shows, the core's own figures (the UI computes nothing)
        found.update(share_read=round(found['read'] / found['planned'], 4), share_passed=round(found['passed'] / found['planned'], 4))
    return found


def write(shelves: dict[str, dict]) -> list[Path]:
    from backend.conversion.store.reading_store import open_store

    return [open_store(name).write_report(SHELF, shelf) for name, shelf in shelves.items()]


def load(knowledge_base: str) -> dict | None:
    """A knowledge base's shelf as last written, or None where the command has not run on this machine."""
    from backend.conversion.store.reading_store import open_store

    path = open_store(knowledge_base).path('reports', SHELF)
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None


HISTORY_FIELDS = ('planned', 'read', 'passed', 'share_passed', 'served', 'served_from_readings')


def history() -> dict:
    """The corpus's milestones, oldest first (X1.a, the operator, 19 Nov: the shelf in the view, in place of a person's file).
    A row holds each knowledge base's figures apart, so a view of the free base alone never shows the other's; the rows taken
    over from that file (up to 19 Nov) hold both bases summed, as `both`."""
    path = data_paths.SHELF_HISTORY
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {
        'about': "the corpus's milestones, written by `python -m backend.search.shelf --milestone NAME`; per row each knowledge "
                 "base's figures, apart", 'rows': []}


def served_works(shelf: dict) -> list[str]:
    """The works a knowledge base's shelf serves at least one page of, by key."""
    return sorted(row['work'] for row in shelf.get('works') or [] if row.get('work') and (row.get('served') or {}).get('pages'))


def milestone_row(shelves: dict[str, dict], name: str, at: str | None = None) -> dict:
    """One milestone: its date, its name, and per knowledge base its shelf's totals that the history keeps and the works it
    serves, so the next milestone can name the works that left or joined (the operator, 24 Nov 2026: a work that left the
    shelf went unnoticed for a night)."""
    return {'at': at or datetime.now(UTC).date().isoformat(), 'milestone': name,
            'bases': {base: {**{field: shelf['totals'].get(field) for field in HISTORY_FIELDS},
                             'served_works': served_works(shelf)} for base, shelf in shelves.items()}}


def shelf_changes(before: dict | None, after: dict) -> dict[str, dict[str, list[str]]]:
    """Per knowledge base, the works that left the shelf and those that joined it between two milestones; empty where the
    earlier milestone kept no list of works (those before 24 Nov 2026)."""
    changes = {}
    for base, now in after['bases'].items():
        then = ((before or {}).get('bases') or {}).get(base) or {}
        if 'served_works' not in then:
            continue
        left = sorted(set(then['served_works']) - set(now['served_works']))
        joined = sorted(set(now['served_works']) - set(then['served_works']))
        if left or joined:
            changes[base] = {'left': left, 'joined': joined}
    return changes


def add_milestone(shelves: dict[str, dict], name: str) -> tuple[Path, dict]:
    """Append one milestone to the corpus's history, earlier rows as they are; and what changed on the shelf since the last
    one that kept its works."""
    kept = history()
    row = milestone_row(shelves, name)
    before = next((earlier for earlier in reversed(kept['rows'])
                   if any('served_works' in values for values in (earlier.get('bases') or {}).values())), None)
    kept['rows'].append(row)
    path = data_paths.SHELF_HISTORY
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(kept, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    return path, shelf_changes(before, row)


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--public-only', action='store_true', help='the free knowledge base alone')
    parser.add_argument('--milestone', help="add a line to the corpus's history, named this (after a round's gates, a choice, an export)")
    args = parser.parse_args()
    shelves = build(args.public_only)
    for path in write(shelves):
        print(f'written {path}')
    if args.milestone:
        path, changes = add_milestone(shelves, args.milestone)
        print(f'milestone written into {path}')
        for base, change in changes.items():
            if change['left']:  # said apart, never inside a summary (the operator, 24 Nov 2026)
                print(f"LEFT THE SHELF ({base}): {', '.join(change['left'])}")
            if change['joined']:
                print(f"joined the shelf ({base}): {', '.join(change['joined'])}")
    for name, shelf in shelves.items():
        print(f"{name}: {json.dumps(shelf['totals'])}")


if __name__ == '__main__':
    main()
