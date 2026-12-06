"""22.a: a reader's formula boxes against a born-digital text layer: a sign cut off, two formulas in one box, prose in a
box, a display formula with no box; an equation's number told from a year and from a reference. Every page is invented."""

import pymupdf

from backend.conversion.measurement import formula_boxes as fb

BOX = (100.0, 100.0, 200.0, 130.0)


def test_a_math_font_is_known_by_its_name_whatever_its_subset_prefix():
    assert all(fb.math_font(name) for name in ('MTMI', 'MTSYN', 'ABCDEF+CMMI10', 'Symbol', 'CambriaMath'))
    assert not any(fb.math_font(name) for name in ('Times-Roman', 'Times-Italic', 'Helvetica', ''))


def test_a_sign_just_outside_its_box_and_in_no_other_block_is_cut():
    inside, over_the_edge, far = (110, 105, 120, 125), (195, 92, 205, 104), (300, 300, 310, 310)
    assert fb.page_faults([BOX], [], [inside, far], [], []).cut == []
    assert fb.page_faults([BOX], [], [inside, over_the_edge], [], []).cut == [0]
    # the same sign inside the paragraph above belongs to that paragraph's inline math, not to the formula
    assert fb.page_faults([BOX], [('paragraph', (90, 80, 300, 105))], [over_the_edge], [], []).cut == []


def test_two_numbers_in_one_box_s_band_and_a_sentence_inside_it_are_faults():
    labels = [(350, 104, 370, 112), (350, 118, 370, 126)]
    assert fb.page_faults([BOX], [], [], [], labels).two_in_one == [0]
    assert fb.page_faults([BOX], [], [], [], labels[:1]).two_in_one == []
    sentence = fb.Line((105, 110, 195, 120), math=0, chars=30, words=6, prose_letters=26)
    assert fb.page_faults([BOX], [], [], [sentence], []).holds_prose == [0]


def test_a_display_formula_with_no_box_is_counted_once_where_it_was_lost():
    paragraph = ('paragraph', (50, 300, 400, 400))
    rows = [fb.Line((80, 310, 200, 322), math=8, chars=9, words=3),  # two rows of one formula, a fraction
            fb.Line((80, 324, 200, 336), math=6, chars=6, words=2),
            fb.Line((80, 350, 300, 362), math=6, chars=10, words=3, prose_letters=4),  # "when p < q": a sentence's end
            fb.Line((80, 500, 200, 512), math=5, chars=5, words=2)]  # in no block at all
    faults = fb.page_faults([], [paragraph], [], rows, [])
    assert (faults.missing_in_text, faults.missing_in_no_block) == (1, 1)
    assert fb.page_faults([(70, 305, 210, 340)], [paragraph], [], rows[:2], []).missing_in_text == 0  # boxed


def test_pieces_of_one_row_are_joined_before_the_share_of_math_is_taken():
    pieces = [fb.Line((60, 100, 150, 112), math=0, chars=20, words=4, prose_letters=18),
              fb.Line((152, 98, 170, 114), math=6, chars=6, words=1)]  # an inline fraction, alone mostly math
    (row,) = fb.rows_of(pieces)
    assert (row.math, row.chars, row.prose_letters) == (6, 26, 18) and row.rect == (60, 98, 170, 114)


def test_an_invented_page_s_layer_gives_its_signs_rows_and_only_true_equation_numbers(tmp_path):
    path = tmp_path / 'herons.pdf'
    with pymupdf.open() as document:
        page = document.new_page(width=400, height=500)
        page.insert_text((60, 100), 'abg=d', fontname='symb', fontsize=10)  # five signs of a math font
        page.insert_text((330, 100), '(1.2)', fontname='helv', fontsize=10)  # an equation's number at the right margin
        page.insert_text((60, 200), 'Herons wade in the shallows and wait for fish', fontname='helv', fontsize=10)
        page.insert_text((330, 200), '(1992)', fontname='helv', fontsize=10)  # a year, not a number
        page.insert_text((60, 300), '(3.1)', fontname='helv', fontsize=10)  # at the left: not an equation's number
        document.save(path)
    with pymupdf.open(path) as document:
        signs, rows, labels = fb.layer_of(document[0])
    assert len(signs) == 5 and len(labels) == 1 and labels[0][0] >= 330
    formula_row = next(row for row in rows if row.math)
    assert formula_row.math == 5 and formula_row.prose_letters == 0
