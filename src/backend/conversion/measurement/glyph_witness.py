"""26.a: a glyph witness per block. What a born-digital page's text layer prints inside a reading's block box, against
what the reading says there, counted without order.

Stage 2 (`checks/page_checks`) aligns a reading's words with the layer's stream in order and leaves every formula body
unverified: a fraction, a subscript or a matrix stands in the layer in another order than in LaTeX, so no order-based
tiling can hold it. Counting needs no order. Per block of a printed class with a box, the letters, digits and accents of
the layer's glyphs whose centre lies in the box are counted against those of the block's text, its inline math, its
table cells, a formula's body as KaTeX renders it (MathML through `reader_scoring.canonical_math`, the scoring's own
canonical form) and the attributes the contract keeps although they are printed (a marker, a number, a label). A glyph
printed more often than read is a **deficit**, the block's mark; read more often than printed, a **surplus**, reported
beside it (often the layer's own loss: a book whose layer drops accented letters, a bar drawn as a rule).

Both sides are decomposed (NFKD) before counting, so "é" printed as one glyph or as an "e" with a spacing accent counts
the same, and a dropped accent is a deficit of its own ("accent:acute"). Case is kept: a capital subscript read small
is a fault. Punctuation, operators and spaces are not counted: a minus is "−" in the layer and "-" in a reading, and
their count says nothing a judge would weigh.

Found on a licensed book's page (6 Dec 2026): two payoff tables read as a LaTeX array lost the last entry of three rows;
stage 2 could not check the formula body, and only a judge reading the page would have seen it.

Own code: the counting is `collections.Counter`; what no maintained tool does is tie a reading's block boxes to a PDF's
glyphs (docling-eval and the DocLayNet tools score boxes against hand-drawn gold, which no licensed book has). A measure,
not a check yet: it changes nothing a judge sees until its own precision is measured (the operator's condition on 27.a).

    python -m backend.conversion.measurement.glyph_witness --knowledge-base licensed --cell LAB-PADDLE-LW1

Writes `glyph_witness_<cell>.json` beside the base's other reports (licensed: local only) and prints counts and page
numbers, never text.
"""

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

import pymupdf

from backend.conversion.measurement.reader_scoring import canonical_math

Rect = tuple[float, float, float, float]

PAD = 2.0  # points a glyph's centre may stand outside its box: anti-aliasing, a box drawn on the image's grid
BASE_GAP = 4.0  # points between an accent's ink and the top of the letter it stands over
NOT_COMPARED = {'figure', 'description', 'decoration', 'watermark', 'box'}  # a picture's text, a description, a frame
PRINTED_ATTRIBUTES = ('marker', 'number', 'label', 'term')
# accents a layer sets as a letter of their own, which NFKD leaves alone
SPACING_ACCENTS = {'ˆ': 'hat', 'ˇ': 'check', 'ˉ': 'bar', '˜': 'tilde', '¯': 'bar', '˙': 'dot', '¨': 'ddot', '˘': 'breve',
                   '´': 'acute', '‾': 'bar'}
MARKS = {'COMBINING ACUTE ACCENT': 'acute', 'COMBINING GRAVE ACCENT': 'grave', 'COMBINING CIRCUMFLEX ACCENT': 'hat',
         'COMBINING TILDE': 'tilde', 'COMBINING MACRON': 'bar', 'COMBINING OVERLINE': 'bar', 'COMBINING DOT ABOVE': 'dot',
         'COMBINING DIAERESIS': 'ddot', 'COMBINING CARON': 'check', 'COMBINING BREVE': 'breve',
         'COMBINING RING ABOVE': 'ring', 'COMBINING CEDILLA': 'cedilla'}
DOTLESS = {'ı': 'i', 'ȷ': 'j'}  # TeX sets an accented i or j on its dotless form: the layer prints "ı" plus the accent
# page furniture is often set in small capitals, a lower-case glyph a reader writes as a capital ("xv" for "XV")
CASELESS = {'page_header', 'page_footer', 'page_number', 'margin_tab'}
# a digit in a math-italic font is an old-style figure or a Greek capital its encoding maps to a digit (MathTime's Φ came
# out as "2" on the first book): not counted, since the reading's "Φ" would stand as a "2" lost
MATH_ITALIC = re.compile(r'MTMI|CMMI', re.I)
OVER = '\\over:'  # canonical_math's token for an accent over its base


@dataclass
class BlockWitness:
    pdf_page: int
    block: str
    cls: str
    printed: int  # glyphs the layer prints in the box, counted
    read: int | None  # None: the block's math KaTeX refused, so the reading's side cannot be counted
    deficit: Counter = field(default_factory=Counter)
    surplus: Counter = field(default_factory=Counter)

    @property
    def marked(self) -> bool:
        return bool(self.deficit)


def glyphs_of(text: str) -> list[str]:
    """The counted glyphs of a text: base letters and digits, and each accent as `accent:<name>`."""
    glyphs = []
    for char in text:
        if char in SPACING_ACCENTS:
            glyphs.append(f'accent:{SPACING_ACCENTS[char]}')
            continue
        for part in unicodedata.normalize('NFKD', DOTLESS.get(char, char)):
            if unicodedata.category(part) == 'Mn':
                name = MARKS.get(unicodedata.name(part, ''))
                if name:
                    glyphs.append(f'accent:{name}')
            elif part.isalnum():
                glyphs.append(part)
    return glyphs


def math_glyphs(mathml: str) -> list[str]:
    """The counted glyphs of rendered math: canonical_math's printed tokens, its accents named as glyphs_of names them."""
    glyphs = []
    for token in canonical_math(mathml):
        if token.startswith(OVER):
            glyphs.append(f'accent:{token[len(OVER):]}')
        elif not token.startswith('\\'):
            glyphs.extend(glyphs_of(token))
    return glyphs


def _mathml(rendered: dict, latex: str, display: bool) -> str | None:
    """The MathML of a formula from page_checks.render_formulas' answer, or from a plain map of (latex, display) to MathML."""
    value = rendered.get((latex, display), rendered.get((latex, not display)))
    if value is None or isinstance(value, str):
        return value
    return value.mathml if value.ok else None


def _segments_glyphs(segments: list, rendered: dict) -> list[str] | None:
    glyphs = []
    for kind, value in segments:
        if kind == 'math':
            mathml = _mathml(rendered, value, False)
            if mathml is None:
                return None
            glyphs.extend(math_glyphs(mathml))
        else:
            glyphs.extend(glyphs_of(value))
    return glyphs


def reading_glyphs(block, rendered: dict) -> list[str] | None:
    """What a block of a reading says, counted; None where its math cannot be rendered."""
    glyphs = [glyph for name in PRINTED_ATTRIBUTES for glyph in glyphs_of(str(block.attrs.get(name) or ''))]
    if block.cls == 'formula':
        mathml = _mathml(rendered, block.body.strip(), True)
        return None if mathml is None else glyphs + math_glyphs(mathml)
    if block.cls == 'code':
        return glyphs + glyphs_of(block.code or block.body)
    if block.cls == 'table':
        for row in block.rows or []:
            for cell in row:
                cell_glyphs = _segments_glyphs((cell.inline or {}).get('segments') or [('text', cell.text)], rendered)
                if cell_glyphs is None:
                    return None
                glyphs.extend(cell_glyphs)
        return glyphs
    if block.inline is not None:
        body = _segments_glyphs(block.inline['segments'], rendered)
        return None if body is None else glyphs + body
    return glyphs + glyphs_of(block.body)


def _base_of(accent: Rect, letters: list[Rect]) -> Rect:
    """Where an accent counts: on the letter under it. A tilde stands above its letter, and over the first line of a block
    it reaches into the box of the block above (two false marks on the first book, both a line's first letter)."""
    below = [rect for rect in letters
             if rect[0] < accent[2] and accent[0] < rect[2] and rect[1] >= accent[1] and rect[1] - accent[3] <= BASE_GAP]
    return min(below, key=lambda rect: rect[1] - accent[3], default=accent)


def layer_glyphs(page: pymupdf.Page) -> list[tuple[str, Rect]]:
    """Every counted glyph of a page's text layer with its own box (the glyph's outline, not the font's height); an accent
    with its letter's box."""
    flags = pymupdf.TEXTFLAGS_RAWDICT | pymupdf.TEXT_ACCURATE_BBOXES
    lines = [[(span['font'], char) for span in line['spans'] for char in span['chars']]
             for block in page.get_text('rawdict', flags=flags)['blocks'] for line in block.get('lines', [])]
    return glyphs_of_lines(lines)


def glyphs_of_lines(lines: list[list[tuple[str, dict]]]) -> list[tuple[str, Rect]]:
    """The counted glyphs of a layer's lines, each line its (font, rawdict char) pairs, every glyph with the box it
    counts in."""
    glyphs = []  # (glyph, box, whether the box is still to be found: an accent alone in its line)
    for chars in lines:
        for index, (font, char) in enumerate(chars):
            rect, lost = tuple(char['bbox']), False
            if char['c'] in SPACING_ACCENTS or unicodedata.category(char['c']) == 'Mn':
                # TeX sets an accent right before its letter ("r´epartition", "˜R"): it counts on that letter
                following = next((other for _, other in chars[index + 1:] if not other['c'].isspace()), None)
                rect, lost = (tuple(following['bbox']), False) if following else (rect, True)
            italic_math = bool(MATH_ITALIC.search(font))
            glyphs.extend((glyph, rect, lost) for glyph in glyphs_of(char['c']) if not (italic_math and glyph.isdigit()))
    letters = [rect for glyph, rect, lost in glyphs if not glyph.startswith('accent:')]
    return [(glyph, _base_of(rect, letters) if lost else rect) for glyph, rect, lost in glyphs]


def turned(page: pymupdf.Page) -> bool:
    """Whether most of a page's text runs across it: a table set sideways on an upright page, whose image the chain turns
    before reading, so the reading's boxes and the layer share no grid (two of the first book's bad pages)."""
    upright = across = 0
    for block in page.get_text('rawdict', flags=pymupdf.TEXTFLAGS_RAWDICT)['blocks']:
        for line in block.get('lines', []):
            count = sum(len(span['chars']) for span in line['spans'])
            if abs(line['dir'][0]) >= 0.9:
                upright += count
            else:
                across += count
    return across > upright


def _holds(box: Rect, rect: Rect) -> bool:
    x, y = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
    return box[0] - PAD <= x <= box[2] + PAD and box[1] - PAD <= y <= box[3] + PAD


def assign(glyphs: list[tuple[str, Rect]], boxes: dict[str, Rect]) -> dict[str, Counter]:
    """Each layer glyph to the box its centre lies in; where boxes overlap, to the smallest. A glyph in no box is left."""
    printed = {name: Counter() for name in boxes}
    by_size = sorted(boxes, key=lambda name: (boxes[name][2] - boxes[name][0]) * (boxes[name][3] - boxes[name][1]))
    for glyph, rect in glyphs:
        owner = next((name for name in by_size if _holds(boxes[name], rect)), None)
        if owner is not None:
            printed[owner][glyph] += 1
    return printed


def witness_page(parsed, page: pymupdf.Page, image_size: tuple[int, int], rendered: dict, pdf_page: int) -> list[BlockWitness]:
    """Every compared block of a page's reading against the page's text layer."""
    scale_x, scale_y = page.rect.width / image_size[0], page.rect.height / image_size[1]
    blocks, boxes = {}, {}
    for block in parsed.blocks:
        raw = str(block.attrs.get('bbox') or '').split()
        if block.cls in NOT_COMPARED or len(raw) != 4:
            continue
        x0, y0, x1, y1 = (float(value) for value in raw)
        blocks[block.id], boxes[block.id] = block, (x0 * scale_x, y0 * scale_y, x1 * scale_x, y1 * scale_y)
    printed = assign(layer_glyphs(page), boxes)
    witnesses = []
    for name, block in blocks.items():
        read = reading_glyphs(block, rendered)
        layer = printed[name]
        if read is None:
            witnesses.append(BlockWitness(pdf_page, name, block.cls, sum(layer.values()), None))
            continue
        said = Counter(read)
        if block.cls in CASELESS:
            layer, said = (Counter(glyph.casefold() for glyph in side.elements()) for side in (layer, said))
        witnesses.append(BlockWitness(pdf_page, name, block.cls, sum(layer.values()), sum(said.values()),
                                      layer - said, said - layer))
    return witnesses


def report_name(cell: str) -> str:
    return f'glyph_witness_{cell}.json'


def seen_pages(store, cell: str) -> dict[tuple[str, int], dict]:
    """What the witness saw of a cell's pages, by (file, pdf_page): the reading it saw (key and text's hash), the blocks it
    marked, whether the page is turned. Empty where it never ran over the cell."""
    path = store.path('reports', report_name(cell))
    if not path.exists():
        return {}
    report = json.loads(path.read_text(encoding='utf-8'))
    return {(file, int(number)): entry for file, work in report['works'].items()
            for number, entry in work.get('witnessed', {}).items()}


def state_of(entry: dict | None, record: dict) -> str:
    """The witness's word on one reading: `clean`, `marked`, `turned` (its image and layer share no grid, so not
    witnessed), or `not witnessed` (the witness saw another text of the page, or none)."""
    same = entry is not None and (entry['reading_key'] == record['reading_key']
                                  or (entry.get('text_sha256') and entry['text_sha256'] == record.get('text_sha256')))
    if not same:
        return 'not witnessed'
    return 'turned' if entry['turned'] else 'marked' if entry['marked'] else 'clean'


def word_on(entry: dict | None, record: dict) -> dict:
    """The witness's word on one reading as the export carries it: its state and the blocks it marked."""
    state = state_of(entry, record)
    return {'state': state, 'marked': list(entry['marked']) if state == 'marked' else []}


def measure(knowledge_base: str, cell: str) -> dict:
    """Every page the cell read, its latest valid reading against the PDF's text layer; the report by work."""
    from backend.configuration import data_paths
    from backend.conversion.checks.page_checks import render_formulas
    from backend.conversion.contract.page_contract import parse
    from backend.conversion.reading import vision_batches
    from backend.conversion.store.reading_export import open_store

    store = open_store(knowledge_base)
    latest: dict[tuple[str, int], dict] = {}
    for record in vision_batches.readings_of((cell,), store):
        if vision_batches.current_class(record, store) != 'ok':
            continue
        page = (record['file'], record['pdf_page'])
        if page not in latest or (record.get('stored_at') or '') > (latest[page].get('stored_at') or ''):
            latest[page] = record
    parsed = {page: parse(store.reading_text(record['reading_key']), record['form']) for page, record in latest.items()}
    rendered = render_formulas(list(parsed.values()))
    folder = data_paths.LICENSED_ARCHIVE if knowledge_base == 'licensed' else data_paths.FREE_RAW
    works: dict[str, dict] = {}
    documents: dict[str, pymupdf.Document] = {}
    try:
        for (file, number), record in sorted(latest.items()):
            document = documents.get(file) or documents.setdefault(file, pymupdf.open(folder / file))
            page = document[number - 1]
            if not record.get('image_size'):
                continue
            work = works.setdefault(file, {'pages': 0, 'turned_pages': [], 'by_class': {}, 'blocks': [], 'witnessed': {}})
            seen = work['witnessed'][str(number)] = {'reading_key': record['reading_key'],
                                                     'text_sha256': record.get('text_sha256'), 'marked': [], 'turned': False}
            if page.rotation or turned(page):
                work['turned_pages'].append(number)  # its image and its layer do not share a grid: not witnessed
                seen['turned'] = True
                continue
            work['pages'] += 1
            for witness in witness_page(parsed[(file, number)], page, record['image_size'], rendered, number):
                if not witness.printed:
                    continue  # nothing of the layer in the box: a scan's page, or a box beside the text
                if witness.marked or witness.read is None:
                    seen['marked'].append(witness.block)
                counts = work['by_class'].setdefault(witness.cls, {'blocks': 0, 'marked': 0, 'unrendered': 0})
                counts['blocks'] += 1
                counts['marked'] += witness.marked
                counts['unrendered'] += witness.read is None
                if witness.marked or witness.read is None:
                    work['blocks'].append({'pdf_page': number, 'block': witness.block, 'cls': witness.cls,
                                           'printed': witness.printed, 'read': witness.read,
                                           'deficit': dict(witness.deficit), 'surplus': dict(witness.surplus)})
    finally:
        for document in documents.values():
            document.close()
    report = {'knowledge_base': knowledge_base, 'cell': cell, 'pad_pt': PAD, 'works': works}
    store.write_report(report_name(cell), report)
    return report


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description="A reading's blocks against a born-digital text layer, counted (26.a).")
    parser.add_argument('--knowledge-base', choices=('free', 'licensed'), required=True)
    parser.add_argument('--cell', required=True)
    args = parser.parse_args(argv)
    report = measure(args.knowledge_base, args.cell)
    for file, work in report['works'].items():
        print(f"{file}: {work['pages']} pages witnessed, {len(work['turned_pages'])} turned and not witnessed")
        for cls, counts in sorted(work['by_class'].items(), key=lambda item: -item[1]['blocks']):
            print(f"  {cls:16} {counts['blocks']:5} blocks, {counts['marked']:4} with a deficit, "
                  f"{counts['unrendered']:3} not rendered")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
