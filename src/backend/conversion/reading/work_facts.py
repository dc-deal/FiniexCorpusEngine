"""A work's free facts before it is read locally, the pilot round's first step (12.a, 14.a, the operator, 5 Dec 2026).

What a PDF's own objects say about how its pages must be read, counted per work and kept, so the shelf shows them and a
choice of works for the local chain starts from them: pages a `/Rotate` turns (one scan stored half its pages upside down),
scans (a page that is one image of itself) with and without a text layer, pages whose text layer is empty, and pages with
formula or table signs as the free rules count them (`page_classes`: math lines, drawn glyphs, drawn clusters; the table
finders, the slowest part, are left out here, so a ruled table counts as a drawn cluster). No model, nothing spent.

Kept in a local file by the PDF's name, time and size, so only a changed file is counted again.

    python -m backend.conversion.reading.work_facts          # every PDF of both bases; prints a line per work
"""

import json
import sys
from pathlib import Path

import pymupdf

from backend.configuration import data_paths
from backend.conversion.reading import page_classes
from backend.conversion.checks.page_checks import MATH_FONTS, _is_glyph
from backend.search.page_images import own_image

CACHE = data_paths.WORKING / 'work_facts.json'
VERSION = 1


def page_facts(page: pymupdf.Page) -> dict:
    text = page.get_text('text').strip()
    scan = own_image(page) is not None
    facts = {'turned': bool(page.rotation % 360), 'scan': scan, 'text_chars': len(text), 'math_lines': 0, 'drawn_glyphs': 0,
             'drawn_clusters': 0}
    if len(text) < page_classes.TEXT_LAYER_CHARS:
        return facts
    for spans in page_classes._lines(page):
        chars = sum(len(span['text'].strip()) for span in spans)
        if not chars:
            continue
        math = sum(len(span['text'].strip()) for span in spans if MATH_FONTS.search(span['font']))
        math += sum(len(page_classes.MATH_CHARS.findall(span['text'])) for span in spans if not MATH_FONTS.search(span['font']))
        facts['math_lines'] += math / chars >= page_classes.MATH_LINE_SHARE
    if not scan:  # a scan's drawings are none; a born-digital page's drawn glyphs and charts are its math and figures
        drawings = page.get_drawings()
        facts['drawn_glyphs'] = sum(1 for drawing in drawings if _is_glyph(drawing))
        area = abs(page.rect)
        facts['drawn_clusters'] = sum(1 for rect in page.cluster_drawings(drawings=drawings)
                                      if abs(rect) / area >= page_classes.DRAWN_AREA_SHARE)
    return facts


def work_facts(path: Path) -> dict:
    """A PDF's facts, counted page by page."""
    with pymupdf.open(path) as document:
        pages = [page_facts(page) for page in document]
    empty = [facts for facts in pages if facts['text_chars'] < page_classes.TEXT_LAYER_CHARS]
    return {'pages': len(pages),
            'turned': sum(facts['turned'] for facts in pages),
            'scans': sum(facts['scan'] for facts in pages),
            'scans_without_text': sum(facts['scan'] and facts['text_chars'] < page_classes.TEXT_LAYER_CHARS for facts in pages),
            'empty_text': len(empty),
            'formula_signs': sum(facts['math_lines'] >= 1 or facts['drawn_glyphs'] >= page_classes.DRAWN_GLYPHS for facts in pages),
            'drawn': sum(facts['drawn_clusters'] >= 1 for facts in pages)}


def facts_of(path: Path, cache: dict) -> dict | None:
    """A PDF's facts from the cache where its file is unchanged, else counted and kept; None where it cannot be read."""
    if not path.exists() or path.suffix.lower() != '.pdf':
        return None
    stat = path.stat()
    key, stamp = path.name, f'{VERSION}:{int(stat.st_mtime)}:{stat.st_size}'
    if (cache.get(key) or {}).get('stamp') == stamp:
        return cache[key]['facts']
    try:
        facts = work_facts(path)
    except (RuntimeError, ValueError, pymupdf.FileDataError):
        return None
    cache[key] = {'stamp': stamp, 'facts': facts}
    return facts


def load_cache() -> dict:
    try:
        return json.loads(CACHE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def save_cache(cache: dict) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_bytes((json.dumps(cache, ensure_ascii=False, indent=1) + '\n').encode('utf-8'))


def main() -> int:
    sys.stdout.reconfigure(encoding='utf-8')
    cache = load_cache()
    paths = sorted(data_paths.LICENSED_ARCHIVE.glob('*.pdf')) + sorted(data_paths.FREE_RAW.rglob('*.pdf'))
    for number, path in enumerate(paths, start=1):
        facts = facts_of(path, cache)
        print(f'{number}/{len(paths)} {path.stem[:40]:40} {facts}', flush=True)
        if number % 10 == 0:
            save_cache(cache)
    save_cache(cache)
    return 0


if __name__ == '__main__':
    sys.exit(main())
