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
