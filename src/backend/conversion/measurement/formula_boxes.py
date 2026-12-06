"""22.a: how well a local reader's formula boxes enclose their formulas, measured with no model against a born-digital page's
text layer, whose glyphs know where every formula sign stands.

Per formula block of a reading (its box in the page image's pixels, scaled to the PDF's points) three faults, and one per
display formula the reading has no box for:

- **cut**: a sign of a math font lies partly or wholly outside the box, close to it, and in no other block (a limit above a
  sum, a subscript under the baseline, the end of a long line): a crop of the box would lose it.
- **two in one**: two equation labels, "(1.9)" and "(1.10)", stand in the box's band: one crop holds two formulas.
- **holds prose**: a line of four words or more with no math sign lies inside the box ("where:", the sentence after).
- **missing**: a row that is mostly math signs, with no more upright letters than an "if", lies in no formula box's band:
  in a text block (read as prose, no crop of its own) or in no block at all (dropped).

A math sign is one set in a math font (`MATH_FONT`: MathTime, Computer Modern's math fonts, the AMS symbols, Symbol, the
fonts named Math); a work whose formulas are drawn as paths, or set in its text font, has none, and the measure says so
rather than passing it. Own code because no maintained tool compares layout boxes with the glyphs of a PDF: docling-eval
and the DocLayNet tools score boxes against hand-drawn gold, which no licensed book has; here the text layer is the gold.

    python -m backend.conversion.measurement.formula_boxes --knowledge-base licensed --cell LAB-PADDLE-LW1

Writes its report beside the base's other reports (licensed: local only) and prints shares and page numbers, never text.
"""

import argparse
import re
import sys
from dataclasses import dataclass, field

import pymupdf

MATH_FONT = re.compile(r'MTMI|MTSY|MTEX|CMMI|CMSY|CMEX|CMBSY|MSAM|MSBM|EUFM|EUEX|STIX|Symbol|Euclid|MathematicalPi|Math', re.I)
# an equation's number: "(12)", "(1.9)", "(4.2a)", at the right margin; never a year in a reference, "(1992)"
LABEL = re.compile(r'^\(\d{1,3}(?:\.\d{1,3})*[a-z]?\)$')
LABEL_RIGHT = 0.6  # its left edge past this share of the page's width
TOLERANCE = 2.0  # points a sign may stand over a box's edge: anti-aliasing, a box drawn on the image's grid
NEAR = 12.0  # points around a box searched for its lost signs: about a line, a limit or a subscript away, never the next formula
PROSE_WORDS = 4
GAP = 4.0  # points between two rows of one formula, a fraction's or an aligned array's
DISPLAY_SHARE = 0.5  # a line this share of math signs or more, and at least three, is a display formula's
DISPLAY_PROSE = 3  # upright text letters a display formula's row may hold ("if", "and"); "when p < q" ends a sentence
# the blocks a display formula is lost into when read as prose; a list item's or a heading's short row of math is inline
# ("1. If A > B:", found on the third look), so neither counts
TEXT_CLASSES = {'paragraph', 'footnote', 'caption', 'quote', 'glossary_entry'}

Rect = tuple[float, float, float, float]


@dataclass(frozen=True)
class Line:
    rect: Rect
    math: int  # signs in a math font
    chars: int  # every sign but spaces
    words: int
    prose_letters: int = 0  # letters in an upright text font: a sentence's, never a formula's own ("if" at most)


@dataclass
class PageFaults:
    boxes: int = 0
    cut: list[int] = field(default_factory=list)  # the boxes' places in the reading's order
    two_in_one: list[int] = field(default_factory=list)
    holds_prose: list[int] = field(default_factory=list)
    missing_in_text: int = 0
    missing_in_no_block: int = 0
    math_signs: int = 0

    @property
    def faulty_boxes(self) -> int:
        return len(set(self.cut) | set(self.two_in_one) | set(self.holds_prose))

    @property
    def faults(self) -> int:
        return self.faulty_boxes + self.missing_in_text + self.missing_in_no_block


def math_font(name: str) -> bool:
    return bool(MATH_FONT.search(name or ''))


def layer_of(page: pymupdf.Page) -> tuple[list[Rect], list[Line], list[Rect]]:
    """A page's text layer as the measure needs it: every math sign's box, every line, every equation label's box."""
    signs, lines, labels = [], [], []
    # each sign's box from its glyph's outline, not from the font's height: a large bracket's font box reaches a line above
    # its ink, and counted every tall bracket as cut (found on the first run, by looking at the page)
    flags = pymupdf.TEXTFLAGS_RAWDICT | pymupdf.TEXT_ACCURATE_BBOXES
    for block in page.get_text('rawdict', flags=flags)['blocks']:
        for line in block.get('lines', []):
            math = chars = prose = 0
            for span in line['spans']:
                text = ''.join(char['c'] for char in span['chars']).strip()
                if LABEL.match(text) and span['bbox'][0] >= LABEL_RIGHT * page.rect.width:
                    labels.append(tuple(span['bbox']))
                    continue
                for char in span['chars']:
                    if char['c'].isspace():
                        continue
                    chars += 1
                    if math_font(span['font']):
                        math += 1
                        signs.append(tuple(char['bbox']))
                    elif char['c'].isalpha() and not re.search(r'Italic|Oblique', span['font'], re.I):
                        prose += 1
            if chars:
                words = len(''.join(char['c'] for span in line['spans'] for char in span['chars']).split())
                lines.append(Line(tuple(line['bbox']), math, chars, words, prose))
    rows = rows_of(lines)
    # a number on a sentence's row is a reference to an equation, "(10.12)" at a line's end, never an equation's own label
    labels = [label for label in labels if not any(row.prose_letters > DISPLAY_PROSE and _in_band(label, row.rect) for row in rows)]
    return signs, rows, labels


def rows_of(lines: list[Line]) -> list[Line]:
    """The text layer's pieces joined into the rows a reader sees: a line with an inline fraction or a symbol comes as several
    pieces, each mostly math alone, and only the row says whether the math stands in a sentence or apart from it. Pieces whose
    heights overlap by half the smaller one are one row."""
    rows: list[Line] = []
    for line in sorted(lines, key=lambda line: (line.rect[1] + line.rect[3]) / 2):
        for at, row in enumerate(rows):
            overlap = min(row.rect[3], line.rect[3]) - max(row.rect[1], line.rect[1])
            if overlap >= 0.5 * min(row.rect[3] - row.rect[1], line.rect[3] - line.rect[1]):
                rows[at] = Line((min(row.rect[0], line.rect[0]), min(row.rect[1], line.rect[1]), max(row.rect[2], line.rect[2]),
                                 max(row.rect[3], line.rect[3])), row.math + line.math, row.chars + line.chars,
                                row.words + line.words, row.prose_letters + line.prose_letters)
                break
        else:
            rows.append(line)
    return rows


def _inside(rect: Rect, box: Rect, tolerance: float = TOLERANCE) -> bool:
    return (rect[0] >= box[0] - tolerance and rect[1] >= box[1] - tolerance and rect[2] <= box[2] + tolerance
            and rect[3] <= box[3] + tolerance)


def _centre_in(rect: Rect, box: Rect) -> bool:
    x, y = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def _overlaps(rect: Rect, box: Rect) -> bool:
    return rect[0] < box[2] and rect[2] > box[0] and rect[1] < box[3] and rect[3] > box[1]


def _in_band(rect: Rect, box: Rect) -> bool:
    centre = (rect[1] + rect[3]) / 2
    return box[1] - TOLERANCE <= centre <= box[3] + TOLERANCE


def page_faults(formulas: list[Rect], others: list[tuple[str, Rect]], signs: list[Rect], lines: list[Line],
                labels: list[Rect]) -> PageFaults:
    """The faults of one page's formula boxes against its text layer; `others` are the reading's other blocks, (class, box)."""
    found = PageFaults(boxes=len(formulas), math_signs=len(signs))
    elsewhere = [box for _, box in others]
    for at, box in enumerate(formulas):
        near = (box[0] - NEAR, box[1] - NEAR, box[2] + NEAR, box[3] + NEAR)
        if any(_overlaps(sign, near) and not _inside(sign, box) and not any(_centre_in(sign, other) for other in elsewhere)
               and not any(_centre_in(sign, own) for own in formulas if own is not box) for sign in signs):
            found.cut.append(at)
        if sum(1 for label in labels if _in_band(label, box)) >= 2:
            found.two_in_one.append(at)
        if any(line.math == 0 and line.words >= PROSE_WORDS and _centre_in(line.rect, box) for line in lines):
            found.holds_prose.append(at)
    display = [line.rect for line in lines if line.math >= 3 and line.math >= DISPLAY_SHARE * line.chars
               and line.prose_letters <= DISPLAY_PROSE]
    # a label alone says nothing missing: one wraps to the line below its boxed formula; the formula's own rows do
    unboxed = sorted((rect for rect in display if not any(_in_band(rect, box) for box in formulas)), key=lambda rect: rect[1])
    clusters: list[list[Rect]] = []  # one formula's rows and its label, counted once: rows closer than a line's gap
    for rect in unboxed:
        if clusters and rect[1] - max(other[3] for other in clusters[-1]) <= GAP:
            clusters[-1].append(rect)
        else:
            clusters.append([rect])
    for cluster in clusters:
        holders = {next((cls for cls, box in others if _centre_in(rect, box)), None) for rect in cluster}
        if holders == {None}:
            found.missing_in_no_block += 1
        elif holders & TEXT_CLASSES:
            found.missing_in_text += 1
    return found


def boxes_of(parsed, scale_x: float, scale_y: float) -> tuple[list[Rect], list[tuple[str, Rect]]]:
    """A reading's formula boxes and its other blocks' boxes, in the PDF's points."""
    formulas, others = [], []
    for block in parsed.blocks:
        raw = str(block.attrs.get('bbox') or '').split()
        if len(raw) != 4:
            continue
        x0, y0, x1, y1 = (float(value) for value in raw)
        rect = (x0 * scale_x, y0 * scale_y, x1 * scale_x, y1 * scale_y)
        (formulas.append(rect) if block.cls == 'formula' else others.append((block.cls, rect)))
    return formulas, others


def measure(knowledge_base: str, cell: str) -> dict:
    """Every page the cell read, its latest valid reading against the PDF's text layer; the report by work."""
    from backend.configuration import data_paths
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
    folder = data_paths.LICENSED_ARCHIVE if knowledge_base == 'licensed' else data_paths.FREE_RAW
    works: dict[str, dict] = {}
    documents: dict[str, pymupdf.Document] = {}
    try:
        for (file, number), record in sorted(latest.items()):
            document = documents.get(file) or documents.setdefault(file, pymupdf.open(folder / file))
            page = document[number - 1]
            width, height = record.get('image_size') or (None, None)
            if not width or page.rotation:
                continue  # a turned page's image and layer do not share a grid
            formulas, others = boxes_of(parse(store.reading_text(record['reading_key']), record['form']),
                                        page.rect.width / width, page.rect.height / height)
            faults = page_faults(formulas, others, *layer_of(page))
            work = works.setdefault(file, {'pages': 0, 'pages_with_math': 0, 'boxes': 0, 'faulty_boxes': 0, 'cut': 0,
                                           'two_in_one': 0, 'holds_prose': 0, 'missing_in_text': 0, 'missing_in_no_block': 0,
                                           'worst': []})
            work['pages'] += 1
            work['pages_with_math'] += bool(faults.math_signs)
            work['boxes'] += faults.boxes
            work['faulty_boxes'] += faults.faulty_boxes
            for name in ('cut', 'two_in_one', 'holds_prose'):
                work[name] += len(getattr(faults, name))
            work['missing_in_text'] += faults.missing_in_text
            work['missing_in_no_block'] += faults.missing_in_no_block
            if faults.faults:
                work['worst'].append({'pdf_page': number, 'faults': faults.faults, 'cut': len(faults.cut),
                                      'two_in_one': len(faults.two_in_one), 'holds_prose': len(faults.holds_prose),
                                      'missing': faults.missing_in_text + faults.missing_in_no_block})
    finally:
        for document in documents.values():
            document.close()
    for work in works.values():
        work['worst'] = sorted(work['worst'], key=lambda row: (-row['faults'], row['pdf_page']))
        work['boxes_clean'] = round(1 - work['faulty_boxes'] / work['boxes'], 3) if work['boxes'] else None
    report = {'knowledge_base': knowledge_base, 'cell': cell, 'tolerance_pt': TOLERANCE, 'near_pt': NEAR, 'works': works}
    store.write_report(f'formula_boxes_{cell}.json', report)
    return report


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description="A local reader's formula boxes against a born-digital text layer (22.a).")
    parser.add_argument('--knowledge-base', choices=('free', 'licensed'), required=True)
    parser.add_argument('--cell', required=True)
    args = parser.parse_args(argv)
    report = measure(args.knowledge_base, args.cell)
    for file, work in report['works'].items():
        print(f"{file}: {work['pages']} pages, {work['pages_with_math']} with math signs, {work['boxes']} formula boxes, "
              f"{work['boxes_clean']} clean; cut {work['cut']}, two in one {work['two_in_one']}, holding prose "
              f"{work['holds_prose']}; display formulas "
              f"without a box: {work['missing_in_text']} in a text block, {work['missing_in_no_block']} in no block")
        print('  worst pages:', ', '.join(f"{row['pdf_page']} ({row['faults']})" for row in work['worst'][:12]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
