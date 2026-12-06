"""Prose words from a born-digital text layer (16.a): inside the bound a block takes the layer's words, outside it, or with
math, markup or untrusted layer words, it stays as read."""
import pymupdf

from backend.conversion.checks.page_checks import LayerWord
from backend.conversion.reading import prose_from_layer
from backend.conversion.reading.prose_from_layer import Layer, mend

BOX = [0.0, 0.0, 1000.0, 100.0]


def _layer(*tokens: str, trusted: bool = True, alias: dict | None = None) -> Layer:
    words = tuple(LayerWord(token, (10.0 + 40 * at, 40.0, 40.0 + 40 * at, 60.0), 'Times', 1,
                            alias=(alias or {}).get(token), trusted=trusted) for at, token in enumerate(tokens))
    return Layer(words, 1.0, 1.0)


def test_one_word_differs_and_takes_the_layer_s_word_inside_the_reader_s_punctuation():
    body, attrs, said = mend('the firm keeps records under Articles 65, of this Regulation for five years', [], BOX,
                             _layer('the', 'firm', 'keeps', 'records', 'under', 'Article', '65', 'of', 'this', 'Regulation',
                                    'for', 'five', 'years'))
    assert body == 'the firm keeps records under Article 65, of this Regulation for five years'
    assert said == [{'read': 'Articles', 'layer': 'Article'}] and attrs == []


def test_a_short_block_s_one_word_falls_below_the_similarity_bound():
    """One word of seven makes a similarity of 0.86: under 0.9, so the block stays as read (the bound as written)."""
    read = 'records under Articles 65 of this Regulation'
    body, _, said = mend(read, [], BOX, _layer('records', 'under', 'Article', '65', 'of', 'this', 'Regulation'))
    assert body == read and said == 'kept: 1 words differ, similarity 0.86'


def test_a_printed_marker_counts_among_the_block_s_words():
    body, attrs, said = mend('Directive 2004/109/EC of the European Parliament and of the Council of 15 December 2004',
                             ['marker="(i)"'], BOX,
                             _layer('1', 'Directive', '2004/109/EC', 'of', 'the', 'European', 'Parliament', 'and', 'of',
                                    'the', 'Council', 'of', '15', 'December', '2004'))
    assert attrs == ['marker="(1)"'] and body.startswith('Directive 2004/109/EC')
    assert said == [{'read': '(i)', 'layer': '1'}]


def test_a_printed_slip_the_reader_set_right_is_taken_as_printed():
    body, _, said = mend('the order of the client should not be considered as such by the firm', [], BOX,
                         _layer('the', 'order', 'of', 'the', 'client', 'should', 'not', 'considered', 'as', 'such', 'by',
                                'the', 'firm'))
    assert body == 'the order of the client should not considered as such by the firm'
    assert said == [{'read': 'be', 'layer': ''}]


def test_more_differing_words_than_the_bound_keep_the_block_as_read():
    read = 'alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu'
    body, _, said = mend(read, [], BOX, _layer('alpha', 'BETA2', 'GAMMA2', 'DELTA2', 'DELTA3', 'zeta', 'eta', 'theta', 'iota',
                                               'kappa', 'lambda', 'mu'))
    assert body == read and said.startswith('kept: 4 words differ')


def test_words_split_otherwise_or_differing_in_punctuation_are_no_difference():
    read = 'a Non-deliverable forward at 10 %. of its value'
    body, _, said = mend(read, [], BOX, _layer('a', 'Non', 'deliverable', 'forward', 'at', '10%', 'of', 'its', 'value'))
    assert body == read and said == 'kept: agrees with the layer'


def test_a_hyphenated_word_s_other_form_is_no_difference():
    read = 'the cross-border flows of capital'
    body, _, said = mend(read, [], BOX, _layer('the', 'crossborder', 'flows', 'of', 'capital',
                                               alias={'crossborder': 'cross-border'}))
    assert body == read and said == 'kept: agrees with the layer'


def test_inline_math_or_markup_keeps_the_block_as_read():
    for read in ('the rate \\(r\\) of the firm', 'see [the rule](https://example.org) here', 'the `code` part'):
        body, _, said = mend(read, [], BOX, _layer('the', 'rate', 'of', 'the', 'firm'))
        assert body == read and said == 'kept: inline math or markup'


def test_a_neighbour_s_words_at_the_box_s_edges_are_neither_counted_nor_taken():
    body, _, said = mend('the firm shall keep records', [], BOX,
                         _layer('L', '87/68', 'Official', 'Journal', 'the', 'firm', 'shall', 'keep', 'records', 'EN'))
    assert body == 'the firm shall keep records' and said == 'kept: agrees with the layer'


def test_an_untrusted_layer_word_in_the_box_keeps_the_block_as_read():
    body, _, said = mend('the firm shall keep records', [], BOX,
                         _layer('the', 'firm', 'shall', 'keep', 'record', trusted=False))
    assert body == 'the firm shall keep records' and said == 'kept: math or garbled words in the layer'


def test_too_few_words_keep_the_block_as_read():
    body, _, said = mend('Article 83', [], BOX, _layer('Article', '84'))
    assert body == 'Article 83' and said == 'kept: too few words'


def test_a_scan_has_no_layer_and_a_born_digital_page_has_one():
    document = pymupdf.open()
    page = document.new_page(width=600, height=800)
    page.insert_text((72, 100), 'The firm shall keep records of every order it receives.')
    layer, said = prose_from_layer.layer_of(page, 1200, 1600)
    assert said == 'born-digital' and len(layer.words) == 10 and layer.x_scale == 0.5
    scan = document.new_page(width=600, height=800)
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 80), False)
    pixmap.clear_with(255)
    scan.insert_image(scan.rect, pixmap=pixmap)
    scan.insert_text((72, 100), 'An OCR layer under the picture of the page, never the print.')
    assert prose_from_layer.layer_of(scan, 1200, 1600) == (None, 'a scan: the page is an image, its layer is no print')


TABLE = ('<table><tr><th>Record</th><th>Rule</th></tr>'
         '<tr><td>Client orders received by the firm</td><td>Articles 65 and 66 of this Regulation</td></tr>'
         '<tr><td>Aggregated transactions of clients</td><td>Article 24(1) of Directive 2014/65/EU</td></tr></table>')
TABLE_LAYER = ('Record', 'Rule', 'Client', 'orders', 'received', 'by', 'the', 'firm', 'Article', '65', 'and', '66', 'of',
               'this', 'Regulation', 'Aggregated', 'transactions', 'of', 'clients', 'Article', '24(1', 'of', 'Directive',
               '2014/65/EU')


def test_a_table_cell_s_word_takes_the_layer_s_word_and_numbers_grid_and_order_stay():
    content, said = prose_from_layer.mend_table(TABLE, BOX, _layer(*TABLE_LAYER))
    assert said == [{'read': 'Articles', 'layer': 'Article'}]
    assert content == TABLE.replace('Articles 65', 'Article 65')


def test_a_table_s_numbers_are_never_compared_or_changed():
    layer = tuple(token.replace('66', '67') for token in TABLE_LAYER)
    content, said = prose_from_layer.mend_table(TABLE, BOX, _layer(*layer))
    assert '66 of this Regulation' in content and said == [{'read': 'Articles', 'layer': 'Article'}]


def test_a_word_missing_from_a_cell_keeps_the_whole_table_as_read():
    layer = TABLE_LAYER[:8] + ('Article', '65', 'and', '66', 'of', 'all', 'this') + TABLE_LAYER[14:]
    content, said = prose_from_layer.mend_table(TABLE, BOX, _layer(*layer))
    assert content == TABLE and said.startswith('kept: not one word for one')


def test_a_cell_with_markup_or_math_keeps_the_table_as_read():
    for cell in ('<b>Client</b> orders', 'the rate \\(r\\) here'):
        table = TABLE.replace('Client orders', cell)
        assert prose_from_layer.mend_table(table, BOX, _layer(*TABLE_LAYER)) == (table, 'kept: inline math or markup in a cell')
    with_break = TABLE.replace('Client orders', 'Client<br>orders')
    content, said = prose_from_layer.mend_table(with_break, BOX, _layer(*TABLE_LAYER))
    assert content == with_break.replace('Articles 65', 'Article 65') and said == [{'read': 'Articles', 'layer': 'Article'}]


# 1.a (assembly /14): a layer that cuts a word at a letter outside ASCII never overwrites the reader's word. The words are
# invented; the case is a licensed book's layer, which gave a name with a "ü" as its first letter alone.
NAMED = ('in the study by Vösterling and his colleagues the authors find that the returns of the funds are persistent '
         'over five years')


def _named_layer(*name: str) -> Layer:
    words = NAMED.split()
    at = words.index('Vösterling')
    return _layer(*words[:at], *name, *words[at + 1:])


def test_a_layer_word_cut_at_a_letter_outside_ascii_never_overwrites_the_reader_s_word():
    for cut in (('V', 'sterling'), ('Vsterling',), ('V',)):
        assert mend(NAMED, [], BOX, _named_layer(*cut)) == (NAMED, [], prose_from_layer.LOST_LETTER), cut
        # /12 and /13 keep their behaviour: they took the cut word, as on the book
        body, _, said = mend(NAMED, [], BOX, _named_layer(*cut), keep_letters=False)
        assert body == NAMED.replace('Vösterling', ' '.join(cut)) and said == [{'read': 'Vösterling', 'layer': ' '.join(cut)}]


def test_the_block_s_other_changes_are_still_made_beside_a_refused_one():
    read = NAMED.replace('returns', 'return')
    body, _, said = mend(read, [], BOX, _named_layer('Vsterling'))
    assert body == NAMED and said == [{'read': 'return', 'layer': 'returns'}]


def test_a_layer_that_brings_the_accent_the_reader_missed_is_still_taken():
    read = NAMED.replace('Vösterling', 'Vosterling')
    body, _, said = mend(read, [], BOX, _named_layer('Vösterling'))
    assert body == NAMED and said == [{'read': 'Vosterling', 'layer': 'Vösterling'}]


def test_a_lost_letter_is_counted_after_compatibility_folding_and_per_letter_case():
    assert prose_from_layer.loses_a_letter('Vösterling', 'V sterling')
    assert prose_from_layer.loses_a_letter('naïve', 'naive') and not prose_from_layer.loses_a_letter('naive', 'naïve')
    assert not prose_from_layer.loses_a_letter('Vösterling', 'Vösterling')  # a combining mark is the same letter
    assert not prose_from_layer.loses_a_letter('VÖSTERLING', 'vösterling')  # case is no letter lost
    assert prose_from_layer.loses_a_letter('Straße', 'Strasse')  # 'ß' is a letter of its own, not folded to 'ss'
    assert not prose_from_layer.loses_a_letter('ﬁnance', 'finance')  # a ligature folds to plain letters


def test_a_table_cell_s_word_cut_at_a_letter_outside_ascii_stays_as_read():
    table = TABLE.replace('Client orders', 'Vösterling orders')
    layer = tuple('Vsterling' if token == 'Client' else token for token in TABLE_LAYER)
    content, said = prose_from_layer.mend_table(table, BOX, _layer(*layer))
    assert content == table.replace('Articles 65', 'Article 65') and said == [{'read': 'Articles', 'layer': 'Article'}]
    content, said = prose_from_layer.mend_table(table.replace('Articles', 'Article'), BOX, _layer(*layer))
    assert said == prose_from_layer.LOST_LETTER
    content, said = prose_from_layer.mend_table(table, BOX, _layer(*layer), keep_letters=False)  # /13 as it was
    assert said == [{'read': 'Vösterling', 'layer': 'Vsterling'}, {'read': 'Articles', 'layer': 'Article'}]
