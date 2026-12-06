"""Prose words from a born-digital text layer (the operator's 16.a, 5 Dec 2026): after a local reader has read a page from
its image, a prose block whose words differ from the page's text layer in a few words takes those words from the layer.
Pilot 7.a found the local chain's faults on a born-digital work to be exactly these: a single word changed ("Articles"
for "Article"), a printed slip set right, a footnote's label (1) read as (i).

The reader stays image-only (OC-2.a): the layer is never its input, and stage 2 still compares the result with the layer.
Structure stays the reader's: block kinds, order, a paragraph's edges, tables, formulas, code and inline math are never
touched; only a prose block's words and its printed marker are. The layer is taken only where it is the print's own text:
a page that is no scan (`page_images.own_image` finds no image of the whole page) with at least `MIN_LAYER_WORDS` words.

A block takes the layer's words only inside the bound written before it was measured (pilot 7.a's pre-registration): at
most `MAX_DIFFERING` tokens differ, each difference counted by its larger side, and the two token sequences agree at least
`MIN_SIMILARITY` (difflib's ratio over case-folded tokens, the same normalisation as stage 2's `tokens_of`). Outside it the
block stays as read and goes to the judge as before. Kept as read, too: a block with inline math or with markup a word
swap could break (code, a link, a span's attributes), with fewer than `MIN_TOKENS` words, or whose box holds fewer than
`MIN_TOKENS` layer words or any untrusted one (math or garbled encoding). Layer words beyond the block's first or last
matched word are neither counted nor taken: an approximate box catches a neighbour's words there.

Every change is returned, so the assembly lists it in the reading's conversion notes: the words as read and as taken.

The operator's 20.a (assembly /13) widens it to a footnote the assembly writes as `other` (its layout label `footnote`,
its marker not parted from its text), mended as prose is, and to the words of a table's cells (`mend_table`): words
only, one for one inside the same cell, a token holding a digit never compared or changed, the grid and order as read.

The operator's 1.a (6 Dec 2026, assembly /14): a change is not made where the layer's side lacks a letter outside ASCII
that the reader's side has (`loses_a_letter`), in prose and in a table's cells alike, as a cell never takes a digit. A
licensed book's text layer cut words at an accented letter (a name with a "ü" came out as its first letter), /12 copied
the cut word over the reader's right one, and stage 2, comparing with the same layer, saw nothing, so the witness rule
left such a page unjudged. A layer that brings an accent the reader missed is still taken. /12 and /13 keep their
behaviour (`keep_letters=False`), so their stored readings are built again byte for byte.

The operator's 31.a (6 Dec 2026, assembly /15, `math_text`): a block with inline math is no longer kept whole. Its math
is blanked for the comparison (the same length of spaces, so every word keeps its place), the layer's math and garbled
words are left out instead of keeping the block, and only one word for one is taken, never an insertion, a deletion or
words merged or split, which around blanked math would be a misalignment rather than a fault; the math itself is never
touched. Display math, a dollar, code, a link or a span's attributes still keep a block whole. With `math_text` the same
change repeated counts once against `MAX_DIFFERING`, in every prose block (a misread term the paragraph uses four
times is one fault). Found by the glyph witness (26.a): a zero read as a letter O, a dropped "s", a printed typo
silently corrected, in paragraphs the layer had right and /14 never mended because they hold a formula. The operator's
32.a (6 Dec 2026, before /15 stored anything): beside blanked math a pair is taken only where its letters differ and its
first letter agrees as printed (`_beside_math_differs`). Assembled over the first licensed book without it, /15 changed
230 words, 219 wrongly: a footnote's mark or a formula's index printed raised in the text's own font, without a space,
sticks to a word in the layer (the layer's words are cut at spaces only), and a math letter's text-font tail lost its
letter. With it, 11 words on 8 pages. The layer knows the raised glyphs by their size and baseline; cutting a word there
would serve stage 2 as well, and is its own question.

No maintained library does this: an OCR post-correction such as a spell checker corrects towards a dictionary, not
towards the page's own text layer; difflib (the standard library) does the alignment.
"""

import difflib
import html
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

import pymupdf

from backend.conversion.checks import page_checks

PROSE_CLASSES = {'paragraph', 'list_item', 'heading', 'caption', 'footnote'}
MAX_DIFFERING = 3
MIN_SIMILARITY = 0.9
MIN_TOKENS = 3
MIN_LAYER_WORDS = 5  # as stage 2's: fewer than this on a page that has words is a scan, or as good as one
BOX_PAD_PT = 4.0  # a reader's box is approximate, as stage 2 allows (`page_checks.BOX_PAD_PT`)
KEPT = re.compile(r'\\\(|\\\[|\$|`|\]\(|\]\{|\{\.')  # inline math, code, a link, a span's attributes
INLINE_MATH = re.compile(r'\\\(.*?\\\)', re.S)
KEPT_BESIDE_MATH = re.compile(r'\\\[|\$|`|\]\(|\]\{|\{\.')  # what keeps a block whole under /15: all but inline math
MARKER = re.compile(r'^marker="([^"]*)"$')
LOST_LETTER = 'kept: the layer lacks a letter outside ASCII the reader has'


@dataclass(frozen=True)
class Layer:
    """A page's trusted layer words with the scale from the reader's image to the page's points."""
    words: tuple
    x_scale: float
    y_scale: float


def layer_of(pdf_page: pymupdf.Page, image_width: int, image_height: int) -> tuple[Layer | None, str]:
    """The page's layer, or None with the reason it is not the print's own text."""
    from backend.search import page_images

    if page_images.own_image(pdf_page) is not None:
        return None, 'a scan: the page is an image, its layer is no print'
    words = tuple(word for word in page_checks.layer_words(pdf_page) if not word.hidden)
    if len(words) < MIN_LAYER_WORDS:
        return None, f'fewer than {MIN_LAYER_WORDS} layer words'
    return Layer(words, pdf_page.rect.width / image_width, pdf_page.rect.height / image_height), 'born-digital'


@lru_cache(maxsize=8)
def _document(path: str) -> pymupdf.Document:
    return pymupdf.open(path)


def layer_for(page: dict) -> tuple[Layer | None, str]:
    """The layer of a manifest page (`file`, `pdf_page`, `width`, `height`), its PDF found as the pipeline finds it."""
    from backend.conversion.reading import reading_cells

    try:
        path = reading_cells.source_of(page['file'])[1]
    except (KeyError, LookupError, ValueError) as missing:
        return None, f'no PDF: {missing}'
    return layer_of(_document(str(path))[page['pdf_page'] - 1], page['width'], page['height'])


def _key(word: str) -> str | None:
    """A reader's word as stage 2 compares it: normalised, its edge punctuation and emphasis marks gone, case folded."""
    tokens = page_checks.tokens_of(word.strip('*_'))
    return tokens[0].casefold() if tokens else None


def _reader_words(body: str) -> list[tuple[str, int, int]]:
    """The body's words with their spans, an amount and its sign or percent joined as stage 2 joins them ('10 %', '$ 5')."""
    words: list[tuple[str, int, int]] = []
    for match in re.finditer(r'\S+', body):
        text, start, end = match.group(0), match.start(), match.end()
        if words and ((text.strip(page_checks.EDGE) == '%' and words[-1][0][-1:].isdigit())
                      or (words[-1][0] in tuple(page_checks.CURRENCY) and text[:1].isdigit())):
            last = words.pop()
            words.append((body[last[1]:end], last[1], end))
            continue
        words.append((text, start, end))
    return words


def _in_box(layer: Layer, box: list[float]) -> list:
    x0, y0, x1, y1 = box[0] * layer.x_scale, box[1] * layer.y_scale, box[2] * layer.x_scale, box[3] * layer.y_scale
    found = []
    for word in layer.words:
        cx, cy = (word.box[0] + word.box[2]) / 2, (word.box[1] + word.box[3]) / 2
        if x0 - BOX_PAD_PT <= cx <= x1 + BOX_PAD_PT and y0 - BOX_PAD_PT <= cy <= y1 + BOX_PAD_PT:
            found.append(word)
    return found


def _letters_outside_ascii(text: str) -> Counter:
    """The letters outside ASCII a text holds, each counted once per occurrence: compatibility forms folded (NFKC, so a
    'ü' written as 'u' and a combining mark is one letter, a ligature 'ﬁ' none) and lower case per letter ('ß' stays)."""
    return Counter(ch.lower() for ch in unicodedata.normalize('NFKC', text) if ch.isalpha() and ord(ch) > 127)


def loses_a_letter(read: str, taken: str) -> bool:
    """Whether the layer's side lacks a letter outside ASCII that the reader's side has (1.a, /14)."""
    return bool(_letters_outside_ascii(read) - _letters_outside_ascii(taken))


def _swap(read: str, taken: str) -> str:
    """One word for one: the layer's letters inside the reader's own punctuation and marks ('(i)' and '1' make '(1)')."""
    lead = len(read) - len(read.lstrip('([{"\'*_'))
    trail = len(read) - len(read.rstrip(')]}"\'*_.,;:!?'))
    return read[:lead] + taken + read[len(read) - trail:]


def _with_math(body: str, math_text: bool) -> bool | None:
    """None where the block is kept whole for its markup; else whether it holds inline math to be blanked (/15)."""
    if not KEPT.search(body):
        return False
    if math_text and INLINE_MATH.search(body) and not KEPT_BESIDE_MATH.search(INLINE_MATH.sub(' ', body)):
        return True
    return None


def _letters(text: str) -> str:
    """A word's letters as printed: compatibility forms folded (NFKC), digits, marks and punctuation gone, case kept."""
    return ''.join(ch for ch in unicodedata.normalize('NFKC', text) if ch.isalpha())


def _beside_math_differs(read: str, layer: str) -> bool:
    """Whether a pair beside blanked math is a fault of the text's word (32.a, /15): its letters differ, case aside, and
    its first letter agrees as printed. The layer's words beside math are cut and joined by its producer: a raised marker
    or index printed without a space sticks to a word ('returns7', 'aWhere', where the 'a' is a footnote's mark), and a
    math letter's text-font tail loses its letter ('-period' of 'T-period'); a word's first letter or its digits alone are
    no evidence there."""
    read_letters, layer_letters = _letters(read), _letters(layer)
    return read_letters.casefold() != layer_letters.casefold() and read_letters[:1] == layer_letters[:1]


def _distinct(changes: list[tuple], reader_keys: list[str], layer_keys: list[str]) -> int:
    """The changes' size with one substitution repeated counted once (/15): 'KOV' for 'K0V' four times is one."""
    seen, size = set(), 0
    for tag, i1, i2, j1, j2 in changes:
        if tag == 'replace' and i2 - i1 == j2 - j1:
            fresh = {(reader_keys[i], layer_keys[j]) for i, j in zip(range(i1, i2), range(j1, j2))} - seen
            seen |= fresh
            size += len(fresh)
        else:
            size += max(i2 - i1, j2 - j1)
    return size


def mend(body: str, attrs: list[str], box: list[float], layer: Layer,
         keep_letters: bool = True, math_text: bool = False) -> tuple[str, list[str], list[dict] | str]:
    """A prose block's body and attributes with its words taken from the layer inside the bound; the changes made, or why
    the block was kept as read. With `keep_letters` (/14) a change whose layer side lacks a letter outside ASCII that the
    reader's side has is not made, each pair of a one-for-one stretch on its own; the block's other changes still are.
    With `math_text` (/15) a block with inline math has its text's words mended one for one, its math blanked and never
    touched, and a change repeated counts once against the bound."""
    with_math = _with_math(body, math_text)
    if with_math is None:
        return body, attrs, 'kept: inline math or markup'
    marker_at = next((at for at, attr in enumerate(attrs) if MARKER.match(attr)), None)
    # the math blanked with spaces of its own length: every word outside it keeps its offsets in the body
    words = _reader_words(INLINE_MATH.sub(lambda found: ' ' * len(found.group(0)), body) if with_math else body)
    reader = ([(MARKER.match(attrs[marker_at]).group(1), -1, -1)] if marker_at is not None else []) + words
    keyed = [(word, _key(word[0])) for word in reader]
    keyed = [(word, key) for word, key in keyed if key]
    inside = _in_box(layer, box)
    if len(keyed) < MIN_TOKENS or len(inside) < MIN_TOKENS:
        return body, attrs, 'kept: too few words'
    if with_math:  # the layer's math words stand for the blanked math: left out, never compared
        inside = [word for word in inside if word.trusted]
        if len(inside) < MIN_TOKENS:
            return body, attrs, 'kept: too few words'
    elif any(not word.trusted for word in inside):
        return body, attrs, 'kept: math or garbled words in the layer'
    reader_keys = [key for _, key in keyed]
    layer_keys = [word.token.casefold() for word in inside]
    matcher = difflib.SequenceMatcher(None, reader_keys, layer_keys, autojunk=False)
    opcodes = matcher.get_opcodes()
    # a neighbour's words caught at the box's edges: layer-only stretches before the first or after the last match
    while opcodes and opcodes[0][0] == 'insert':
        opcodes = opcodes[1:]
    while opcodes and opcodes[-1][0] == 'insert':
        opcodes = opcodes[:-1]
    changes = []
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == 'equal':
            continue
        if tag == 'replace' and i2 - i1 == j2 - j1:  # a hyphenated word's other form is no difference
            pairs = [(i, j) for i, j in zip(range(i1, i2), range(j1, j2))
                     if (inside[j].alias or '').casefold() != reader_keys[i]]
            if not pairs:
                continue
        # words split otherwise or differing in punctuation only are no difference, as stage 2 rules it
        # (`page_checks._claim_split_words`: a layer's whitespace is its producer's guess): 'Non-deliverable', '10 %.'
        if ''.join(page_checks._loose(keyed[i][0][0]) for i in range(i1, i2)) \
                == ''.join(page_checks._loose(inside[j].token) for j in range(j1, j2)):
            continue
        if with_math and (tag != 'replace' or i2 - i1 != j2 - j1):
            continue  # around blanked math only one word for one: anything else is the math's own place
        if with_math:  # 32.a: each pair on its own, taken only where its letters differ and the first one agrees
            changes.extend(('replace', i, i + 1, j, j + 1) for i, j in zip(range(i1, i2), range(j1, j2))
                           if _beside_math_differs(keyed[i][0][0], inside[j].token))
            continue
        changes.append((tag, i1, i2, j1, j2))
    if not changes:
        return body, attrs, 'kept: agrees with the layer'
    differing = (_distinct(changes, reader_keys, layer_keys) if math_text
                 else sum(max(i2 - i1, j2 - j1) for _, i1, i2, j1, j2 in changes))
    first_layer, last_layer = opcodes[0][3], opcodes[-1][4]
    similarity = difflib.SequenceMatcher(None, reader_keys, layer_keys[first_layer:last_layer], autojunk=False).ratio()
    if differing > MAX_DIFFERING or similarity < MIN_SIMILARITY:
        return body, attrs, f'kept: {differing} words differ, similarity {similarity:.2f}'
    attrs, edits, made, refused = list(attrs), [], [], 0
    for tag, i1, i2, j1, j2 in changes:
        read = [keyed[i][0] for i in range(i1, i2)]
        taken = [inside[j].token for j in range(j1, j2)]
        if keep_letters and tag == 'replace' and len(read) == len(taken):  # one for one: each pair on its own (1.a)
            pairs = [(word, new) for word, new in zip(read, taken) if not loses_a_letter(word[0], new)]
            refused += len(read) - len(pairs)
            if not pairs:
                continue
            read, taken = [word for word, _ in pairs], [new for _, new in pairs]
        elif keep_letters and loses_a_letter(' '.join(word[0] for word in read), ' '.join(taken)):
            refused += 1
            continue
        made.append({'read': ' '.join(word[0] for word in read), 'layer': ' '.join(taken)})
        if read and read[0][1] == -1:  # the marker
            new = _swap(read[0][0], taken[0]) if taken else read[0][0]
            attrs[marker_at] = f'marker="{new}"'
            read, taken = read[1:], taken[1:]
            if not read and not taken:
                continue
        if tag == 'replace' and len(read) == len(taken):
            edits.extend((word[1], word[2], _swap(word[0], new)) for word, new in zip(read, taken))
        elif read:  # a deletion, or several words for others: the stretch as the layer has it
            start, end = read[0][1], read[-1][2]
            if not taken:
                end = end + 1 if end < len(body) and body[end] == ' ' else end
                start = start - 1 if end == read[-1][2] and start > 0 and body[start - 1] == ' ' else start
            edits.append((start, end, ' '.join(taken)))
        else:  # an insertion after the reader's previous word
            before = keyed[i1 - 1][0] if i1 > 0 else None
            at = before[2] if before and before[2] >= 0 else 0
            edits.append((at, at, (' ' if at else '') + ' '.join(taken) + ('' if at else ' ')))
    if not made and refused:
        return body, attrs, LOST_LETTER
    for start, end, text in sorted(edits, reverse=True):
        body = body[:start] + text + body[end:]
    return body, attrs, made


# ---------------------------------------------------------------- the words in a table's cells (20.a)

CELL = re.compile(r'(<t[dh]\b[^>]*>)(.*?)(</t[dh]>)', re.S)
CELL_WORD = re.compile(r'[^\s<>]+')
CELL_KEPT = re.compile(r'<(?!br\s*/?>)|\\\(|\\\[|\$|`')  # any tag but a line break, inline math, code
LINE_BREAK = re.compile(r'<br\s*/?>')


def _has_digit(text: str) -> bool:
    return any(ch.isdigit() for ch in text)


def mend_table(content: str, box: list[float], layer: Layer, keep_letters: bool = True) -> tuple[str, list[dict] | str]:
    """A table's HTML with the words of its cells taken from the layer inside the bound (20.a): words only, one for one
    inside the same cell. A token holding a digit is compared on neither side and never changed; the grid, the cells and
    their order stay as read. An insertion, a deletion or words merged or split keep the whole table as read, and so does
    a cell with inline math, code or a tag other than a line break. With `keep_letters` (/14) a word whose layer word
    lacks a letter outside ASCII it has stays as read. Returns the content and the changes, or why kept."""
    cells = list(CELL.finditer(content))
    if not cells:
        return content, 'kept: no cells'
    if any(CELL_KEPT.search(cell.group(2)) for cell in cells):
        return content, 'kept: inline math or markup in a cell'
    words = []  # (text, absolute start, absolute end, key)
    for cell in cells:
        masked = LINE_BREAK.sub(lambda tag: ' ' * len(tag.group(0)), cell.group(2))  # a line break parts words, is none
        for match in CELL_WORD.finditer(masked):
            text = html.unescape(match.group(0))
            if _has_digit(text):
                continue
            key = _key(text)
            if key:
                words.append((match.group(0), cell.start(2) + match.start(), cell.start(2) + match.end(), key))
    inside = [word for word in _in_box(layer, box) if not _has_digit(word.token)]
    if len(words) < MIN_TOKENS or len(inside) < MIN_TOKENS:
        return content, 'kept: too few words'
    if any(not word.trusted for word in inside):
        return content, 'kept: math or garbled words in the layer'
    reader_keys = [word[3] for word in words]
    layer_keys = [word.token.casefold() for word in inside]
    opcodes = difflib.SequenceMatcher(None, reader_keys, layer_keys, autojunk=False).get_opcodes()
    while opcodes and opcodes[0][0] == 'insert':
        opcodes = opcodes[1:]
    while opcodes and opcodes[-1][0] == 'insert':
        opcodes = opcodes[:-1]
    pairs = []
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == 'equal':
            continue
        if ''.join(page_checks._loose(words[i][0]) for i in range(i1, i2)) \
                == ''.join(page_checks._loose(inside[j].token) for j in range(j1, j2)):
            continue  # split otherwise or punctuation alone, as stage 2 rules it
        if tag != 'replace' or i2 - i1 != j2 - j1:
            return content, f'kept: not one word for one ({tag})'
        pairs.extend((i, j) for i, j in zip(range(i1, i2), range(j1, j2))
                     if (inside[j].alias or '').casefold() != reader_keys[i])
    if not pairs:
        return content, 'kept: agrees with the layer'
    first_layer, last_layer = opcodes[0][3], opcodes[-1][4]
    similarity = difflib.SequenceMatcher(None, reader_keys, layer_keys[first_layer:last_layer], autojunk=False).ratio()
    if len(pairs) > MAX_DIFFERING or similarity < MIN_SIMILARITY:
        return content, f'kept: {len(pairs)} words differ, similarity {similarity:.2f}'
    if keep_letters:  # 1.a: a cut word never overwrites a reader's word that has the letter
        pairs = [(i, j) for i, j in pairs if not loses_a_letter(html.unescape(words[i][0]), inside[j].token)]
        if not pairs:
            return content, LOST_LETTER
    made = []
    for i, j in sorted(pairs, reverse=True):
        read, start, end, _ = words[i]
        content = content[:start] + _swap(read, html.escape(inside[j].token, quote=False)) + content[end:]
        made.append({'read': html.unescape(read), 'layer': inside[j].token})
    return content, made[::-1]
