"""26.a: the glyph witness counts what a born-digital page prints inside a block's box against what the reading says
there, without order: a lost entry of a matrix, a dropped accent, a zero read as a letter. Every page is invented."""

import pymupdf

from backend.conversion.contract.page_contract import Block, ParsedPage
from backend.conversion.measurement import glyph_witness as gw

MATRIX = r'\begin{array}{cc}1-q; & q \\ q; & 1-q\end{array}'
# the MathML of MATRIX with its last q lost, as KaTeX writes an array: a table of rows and cells
MATRIX_LOST = ('<math><mtable><mtr><mtd><mn>1</mn><mo>−</mo><mi>q</mi><mo>;</mo></mtd><mtd><mi>q</mi></mtd></mtr>'
               '<mtr><mtd><mi>q</mi><mo>;</mo></mtd><mtd><mn>1</mn><mo>−</mo></mtd></mtr></mtable></math>')


def test_a_letter_counts_the_same_composed_or_set_with_its_accent_and_punctuation_not_at_all():
    assert sorted(gw.glyphs_of('é')) == sorted(gw.glyphs_of('´e')) == ['accent:acute', 'e']
    assert gw.glyphs_of('ﬁ') == ['f', 'i']  # a ligature is its letters
    assert sorted(gw.glyphs_of('´ı')) == sorted(gw.glyphs_of('í'))  # TeX's dotless i under an accent
    assert gw.glyphs_of('˜') == ['accent:tilde']
    assert gw.glyphs_of('1 − p; (2.3), x') == ['1', 'p', '2', '3', 'x']  # a minus, a bracket, a comma: not counted
    assert gw.glyphs_of('L0M') != gw.glyphs_of('LOM')  # a zero is no letter O, and case is kept


def test_rendered_math_counts_its_printed_signs_and_names_its_accents():
    mathml = '<math><mover accent="true"><mi>R</mi><mo>~</mo></mover><mo>=</mo><mi>α</mi></math>'
    assert gw.math_glyphs(mathml) == ['accent:tilde', 'R', 'α']


def test_a_glyph_goes_to_the_smallest_box_its_centre_lies_in_and_to_none_outside():
    boxes = {'big': (0, 0, 200, 200), 'small': (50, 50, 100, 100)}
    printed = gw.assign([('a', (60, 60, 64, 66)), ('b', (150, 150, 154, 156)), ('c', (300, 300, 304, 306))], boxes)
    assert printed['small'] == {'a': 1} and printed['big'] == {'b': 1}


def _matrix_page(path):
    with pymupdf.open() as document:
        page = document.new_page(width=400, height=300)
        page.insert_text((60, 100), '1 - q; q', fontname='helv', fontsize=10)
        page.insert_text((60, 114), 'q; 1 - q', fontname='helv', fontsize=10)
        page.insert_text((60, 200), 'Herons wade', fontname='helv', fontsize=10)
        document.save(path)


def test_a_matrix_that_lost_an_entry_has_a_deficit_and_a_true_paragraph_none(tmp_path):
    path = tmp_path / 'matrix.pdf'
    _matrix_page(path)
    # the reading's boxes in the image's pixels, an image twice the page's size
    formula = Block('b01', 'formula', {'bbox': '100 170 300 240'}, MATRIX, 1)
    paragraph = Block('b02', 'paragraph', {'bbox': '100 380 400 410'}, 'Herons wade', 2,
                      inline={'segments': [('text', 'Herons wade')]})
    parsed = ParsedPage('page1', {}, [formula, paragraph])
    with pymupdf.open(path) as document:
        witnesses = {w.block: w for w in gw.witness_page(parsed, document[0], (800, 600), {(MATRIX, True): MATRIX_LOST}, 1)}
    assert witnesses['b01'].deficit == {'q': 1} and witnesses['b01'].marked
    assert not witnesses['b02'].marked and witnesses['b02'].printed == 10
    # math KaTeX refused cannot be counted: the block is reported, never passed
    with pymupdf.open(path) as document:
        refused = gw.witness_page(ParsedPage('page1', {}, [formula]), document[0], (800, 600), {}, 1)
    assert refused[0].read is None and not refused[0].marked


def _char(c, x0, y0, x1, y1, font='Times-Roman'):
    return font, {'c': c, 'bbox': (x0, y0, x1, y1)}


def test_an_accent_counts_on_the_letter_it_stands_over_never_in_the_block_above():
    # a base-14 font cannot set a spacing tilde on an invented page, so the lines are given as rawdict gives them
    word = [_char('r', 60, 91, 64, 100), _char('´', 64, 91, 67, 100), _char('e', 64, 91, 69, 100)]
    math = [_char('˜', 80, 111, 85, 114, 'MTSYN'), _char('R', 80, 115, 87, 122, 'MTMI')]
    alone = [[_char('˜', 60, 131, 65, 134, 'MTSYN')], [_char('R', 60, 135, 67, 142, 'MTMI'), _char('i', 70, 135, 72, 142)]]
    glyphs = dict((glyph, rect) for glyph, rect in gw.glyphs_of_lines([word]))
    assert glyphs['accent:acute'] == (64, 91, 69, 100)  # TeX's accent before its letter: the e's box, its own line
    glyphs = dict(gw.glyphs_of_lines([math]))
    assert glyphs['accent:tilde'] == (80, 115, 87, 122)
    # an accent raised into a line of its own counts on the letter right under it, so a box ending above that
    # letter's line never holds it (the block above, on the first book)
    glyphs = dict(gw.glyphs_of_lines(alone))
    assert glyphs['accent:tilde'] == (60, 135, 67, 142)


def test_a_digit_in_a_math_italic_font_is_not_counted():
    # MathTime's Greek capitals came out of one book's layer as digits: Φ as "2"
    assert [glyph for glyph, _ in gw.glyphs_of_lines([[_char('2', 0, 0, 5, 8, 'MTMI'), _char('2', 6, 0, 11, 8)]])] == ['2']


def test_a_page_whose_text_runs_across_it_is_turned(tmp_path):
    path = tmp_path / 'turned.pdf'
    with pymupdf.open() as document:
        upright = document.new_page(width=400, height=300)
        upright.insert_text((60, 100), 'Herons wade in the shallows', fontname='helv', fontsize=10)
        sideways = document.new_page(width=400, height=300)
        sideways.insert_text((100, 250), 'Herons wade in the shallows', fontname='helv', fontsize=10, rotate=90)
        document.save(path)
    with pymupdf.open(path) as document:
        assert not gw.turned(document[0]) and gw.turned(document[1])


def test_the_witness_s_word_holds_for_the_text_it_saw_and_for_nothing_else():
    entry = {'reading_key': 'k1', 'text_sha256': 's1', 'marked': ['b06'], 'turned': False}
    assert gw.state_of(entry, {'reading_key': 'k1', 'text_sha256': 's1'}) == 'marked'
    assert gw.state_of(entry, {'reading_key': 'k2', 'text_sha256': 's1'}) == 'marked'  # the same text read again
    assert gw.state_of(entry, {'reading_key': 'k3', 'text_sha256': 's3'}) == 'not witnessed'  # a newer text
    assert gw.state_of(None, {'reading_key': 'k1', 'text_sha256': 's1'}) == 'not witnessed'
    assert gw.state_of({**entry, 'text_sha256': None}, {'reading_key': 'k2', 'text_sha256': None}) == 'not witnessed'
    assert gw.state_of({**entry, 'marked': []}, {'reading_key': 'k1'}) == 'clean'
    assert gw.state_of({**entry, 'marked': [], 'turned': True}, {'reading_key': 'k1'}) == 'turned'
    assert gw.word_on(entry, {'reading_key': 'k1'}) == {'state': 'marked', 'marked': ['b06']}
