"""A document pipeline's blocks into page/1 (decision 51, 28 Nov): real boxes, an equation number bound to the formula whose
row it shares, the page's number as the printed label, a table from its raw answer, never the pipeline's rewritten HTML."""

import pytest

from backend.conversion.contract.page_contract import Expected, parse
from backend.conversion.reading import local_reader

PAGE = {'work': 'w', 'pdf_page': 3, 'width': 1000, 'height': 1400}


def block(label, box, raw, **more):
    return {'label': label, 'box': box, 'raw': raw, **more}


RESULT = {'blocks': [
    block('number', [60, 30, 90, 50], '12'),
    block('header', [100, 30, 600, 50], 'Chapter 2 • Interest'),
    block('paragraph_title', [100, 100, 600, 130], '## Simple Interest'),
    block('text', [100, 150, 900, 220], 'A deposit of $1,000 earns \\(r = 4\\%\\)\na year.'),
    block('display_formula', [300, 240, 700, 280], '\\[FV = PV \\times (1 + r)\\]'),
    block('formula_number', [880, 245, 920, 275], '(2.1)'),
    block('display_formula', [300, 300, 700, 340], '\\[PV = FV / (1 + r) \\tag{2.2}\\]'),
    block('table', [100, 400, 900, 600], '<fcel>a<fcel>b<nl>', html_from_raw='<table><tr><td>a</td><td>b</td></tr></table>',
          content='<table><tr><td>rewritten</td></tr></table>'),
    block('table_title', [100, 610, 600, 630], 'Table 2.1 Rates'),
    block('seal', [100, 700, 200, 800], ''),
    block('mystery', [100, 900, 600, 930], 'something'),
]}


def test_the_blocks_become_a_valid_page_with_real_boxes():
    text, notes = local_reader.blocks_page(RESULT, PAGE)
    page = parse(text, 'markdown', Expected('w', 3, (1000, 1400)))
    assert page.valid, page.errors
    assert page.front['printed_label'] == '12' and page.front['label_position'] == 'header'
    assert page.block('b04').bbox == (100, 150, 900, 220)
    assert notes['converter'] == local_reader.BLOCKS_CONVERTER and notes['numbers_bound'] == 1


def test_an_equation_number_and_a_tag_become_the_formula_label():
    text, _ = local_reader.blocks_page(RESULT, PAGE)
    page = parse(text, 'markdown', Expected('w', 3, (1000, 1400)))
    formulas = [one for one in page.blocks if one.cls == 'formula']
    assert [one.attrs.get('label') for one in formulas] == ['2.1', '2.2']
    assert all('\\tag' not in one.body for one in formulas)
    assert not any(one.body == '(2.1)' for one in page.blocks)  # the bound number is written once, as the label


def test_a_table_comes_from_its_raw_answer_and_its_caption_names_it():
    text, _ = local_reader.blocks_page(RESULT, PAGE)
    page = parse(text, 'markdown', Expected('w', 3, (1000, 1400)))
    table = next(one for one in page.blocks if one.cls == 'table')
    assert 'rewritten' not in table.body and 'a' in table.body
    caption = next(one for one in page.blocks if one.cls == 'caption')
    assert caption.attrs['of'] == table.id


def test_a_number_joins_the_formula_before_it_in_reading_order_even_where_another_row_overlaps_it_more():
    # v1 took the most-shared row alone: (2) shares more height with the first formula than with its own (carta p. 5)
    close = {'blocks': [
        block('display_formula', [300, 100, 700, 160], '\\[a = b\\]'),
        block('formula_number', [880, 110, 920, 150], '(1)'),
        block('display_formula', [300, 150, 700, 175], '\\[c = d\\]'),
        block('formula_number', [880, 140, 920, 170], '(2)'),
    ]}
    text, _ = local_reader.blocks_page(close, PAGE)
    page = parse(text, 'markdown')
    assert [one.attrs.get('label') for one in page.blocks if one.cls == 'formula'] == ['1', '2']


def test_the_form_repair_mends_only_dollars_in_math_and_dollar_math_in_prose():
    text = ('::: {#b01 .formula bbox="0 0 1 1"}\nPV = $1,000 \\times 2\n:::\n'
            '::: {#b02 .paragraph bbox="0 0 1 1"}\nA rate $r^2$ on $1.60 and $2.\n:::\n')
    mended = local_reader.form_repaired(text)
    assert 'PV = \\$1,000' in mended and 'A rate \\(r^2\\) on $1.60 and $2.' in mended
    assert local_reader.form_repaired(mended) == mended  # mended once, nothing left to mend


def test_the_repair_pairs_dollars_from_the_left_and_leaves_money_and_written_math_alone():
    # found 28 Nov: the stretch between two `$f$` was made math once a `\( \)` stood in it (carta p. 5), and a table head's
    # "Value ($)" became "Value (\(" (finance p. 405)
    prose = ('::: {#b01 .paragraph bbox="0 0 1 1"}\nThe fraction $f$ maximises \\(g_{x}(f)\\), w.r.t $f$, and $h^2$.\n:::\n'
             '::: {#b02 .table bbox="0 0 1 1"}\n<table><tr><td>Value ($)</td><td>\\(\\frac{1}{2}\\)</td></tr></table>\n:::\n')
    mended = local_reader.form_repaired(prose)
    assert 'The fraction $f$ maximises \\(g_{x}(f)\\), w.r.t $f$, and \\(h^2\\).' in mended
    assert '<td>Value ($)</td>' in mended
    assert local_reader.form_repaired(mended) == mended


def _bodies(result, layout=True):
    text, notes = local_reader.blocks_page(result, PAGE, 7 if layout else 6)
    return [one.body for one in parse(text, 'markdown').blocks], notes


def test_the_layout_assembly_puts_a_block_after_one_it_stands_above_back_in_place():
    # finance p. 445: R's values came before their head; accounting p. 767: item 2 before item 1
    swapped = {'blocks': [
        block('text', [100, 100, 600, 130], 'Coefficients:', index=1),
        block('algorithm', [100, 300, 400, 330], '-0.3453 0.8641', index=2),
        block('text', [100, 220, 450, 250], '(Intercept) SP500', index=3),
        block('text', [600, 200, 900, 230], 'a column beside', index=4),
    ]}
    bodies, notes = _bodies(swapped)
    assert bodies == ['Coefficients:', '(Intercept) SP500', '-0.3453 0.8641', 'a column beside']
    assert notes['converter'] == 'paddle-blocks-to-page1/7' and notes['blocks']['order mended'] == 1
    assert _bodies(swapped, layout=False)[0][1] == '-0.3453 0.8641'  # /6 keeps the vendor's order


def test_a_gap_region_stands_after_the_block_above_it_in_its_column():
    # finance p. 446: the "1" of R's output, which no layout region covered
    gapped = {'blocks': [
        block('text', [190, 1620, 480, 1660], '> predict(model, a)', index=10),
        block('text', [190, 1770, 320, 1806], '4.839062', index=11),
        block('text', [900, 1500, 1400, 1540], 'beside, above', index=12),
        block('text', [194, 1701, 219, 1733], '', index=1000, second_text='1', added='gap'),
    ]}
    bodies, notes = _bodies(gapped)
    assert bodies == ['> predict(model, a)', '1', '4.839062', 'beside, above']
    assert notes['blocks']['regions added'] == 1 and notes['source_index']['b02'] == 1000


def test_a_union_replaces_the_two_regions_it_covers_where_the_first_stood():
    # finance p. 393: two text regions over the same line; the second read it again and broke off
    doubled = {'blocks': [
        block('text', [100, 50, 900, 80], 'Before.', index=6),
        block('text', [197, 576, 1441, 609], 'Now take the square root.', index=7, merged_into=1001),
        block('text', [188, 579, 1178, 683], 'Now take the sq. Thus, the formula', index=8, merged_into=1001),
        block('text', [100, 700, 900, 740], 'After.', index=9),
        block('text', [188, 576, 1441, 683], '', index=1001, added='union', merges=[7, 8],
              second_text='Now take the square root. Thus, the formula is \\(s = \\sqrt{x}\\).'),
    ]}
    bodies, notes = _bodies(doubled)
    assert bodies == ['Before.', 'Now take the square root. Thus, the formula is \\(s = \\sqrt{x}\\).', 'After.']
    assert notes['blocks']['regions merged'] == 2
    assert 'Now take the sq.' in ' '.join(_bodies(doubled, layout=False)[0])


def test_a_table_read_again_as_html_replaces_the_first_readers_and_loses_its_fence():
    tabled = {'blocks': [block('table', [100, 400, 900, 600], '<fcel>a<nl>', index=1,
                               html_from_raw='<table><tr><td>a b</td></tr></table>',
                               second_html='```html\n<table><tr><td>a</td></tr><tr><td>b</td></tr></table>\n```')]}
    text, notes = local_reader.blocks_page(tabled, PAGE, 7)
    table = next(one for one in parse(text, 'markdown').blocks if one.cls == 'table')
    assert [[cell.text for cell in row] for row in table.rows] == [['a'], ['b']] and notes['blocks']['table read again'] == 1
    broken = {'blocks': [{**tabled['blocks'][0], 'second_html': 'I cannot read this table.'}]}
    text, _ = local_reader.blocks_page(broken, PAGE, 7)
    assert '<td>a b</td>' in text  # an answer that is no table leaves the first reader's


def test_a_cells_written_line_break_becomes_br_outside_math_only():
    # finance p. 393: OTSL kept "Column 1\nx" as two characters; inside math \neq is a command and stays
    cell = '<table><tr><td>Column 1\\nx</td><td>Column 2\\n\\((x \\neq \\nu)\\)</td></tr></table>'
    text, notes = local_reader.blocks_page({'blocks': [block('table', [100, 400, 900, 600], '<fcel>', html_from_raw=cell)]},
                                           PAGE, 7)
    table = next(one for one in parse(text, 'markdown').blocks if one.cls == 'table')
    assert '<td>Column 1<br>x</td>' in table.body and '\\((x \\neq \\nu)\\)' in table.body
    assert notes['blocks']['cell breaks mended'] == 1
    assert 'Column 1\\nx' in local_reader.blocks_page({'blocks': [block('table', [100, 400, 900, 600], '<fcel>', html_from_raw=cell)]},
                                                      PAGE, 6)[0]  # /6 keeps it as it was


def _formulas(result):
    text, notes = local_reader.blocks_page(result, PAGE, 8)
    page = parse(text, 'markdown')
    assert page.valid, page.errors
    return [(one.body, one.attrs.get('label')) for one in page.blocks if one.cls == 'formula'], notes


def test_a_derivation_cut_line_by_line_is_one_aligned_block_with_its_one_label():
    # finance p. 204: three lines, the number printed beside the middle one and read as a region between them
    lines = {'blocks': [
        block('display_formula', [196, 853, 973, 892], '\\[3\\text{ years: } FV = 1.12\\]', index=1),
        block('display_formula', [192, 899, 984, 937], '\\[10\\text{ years: } FV = 1.48\\]', index=2),
        block('formula_number', [930, 900, 990, 930], '7.10', index=3),
        block('display_formula', [191, 944, 998, 982], '\\[50\\text{ years: } FV = 7.10\\]', index=4),
        block('display_formula', [191, 1100, 998, 1140], '\\[a = b\\]', index=5),  # far below: its own
    ]}
    found, notes = _formulas(lines)
    assert found[0] == ('\\begin{aligned}3\\text{ years: } FV = 1.12 \\\\ 10\\text{ years: } FV = 1.48 \\\\ '
                        '50\\text{ years: } FV = 7.10\\end{aligned}', '7.10')
    assert found[1] == ('a = b', None) and notes['blocks']['formula lines joined'] == 2
    assert notes['joined_regions'] == {'b01': [1, 2, 4]}  # a finding on the joined block reaches every line's region
    assert notes['converter'] == 'paddle-blocks-to-page1/8'


def test_two_numbered_formulas_close_together_stay_two():
    numbered = {'blocks': [
        block('display_formula', [300, 100, 700, 140], '\\[a = b\\]', index=1),
        block('formula_number', [880, 105, 920, 135], '(1)', index=2),
        block('display_formula', [300, 150, 700, 190], '\\[c = d\\]', index=3),
        block('formula_number', [880, 155, 920, 185], '(2)', index=4),
    ]}
    assert _formulas(numbered)[0] == [('a = b', '1'), ('c = d', '2')]


def test_an_equation_number_read_as_a_power_of_an_amount_becomes_the_label():
    # finance p. 486: "- \$16,000^{16.2} = \$2,835.63"; a power of a bare number or a bracket is the formula's own
    powered = {'blocks': [
        block('display_formula', [53, 371, 978, 511], '\\[NPV = \\$5,000 - \\$16,000^{16.2} = \\$2,835.63\\]', index=1),
        block('display_formula', [53, 600, 978, 640], '\\[FV = (1.04)^{10} \\times 1.09^{2.5} = x^{16.2}\\]', index=2),
    ]}
    found, notes = _formulas(powered)
    assert found == [('NPV = \\$5,000 - \\$16,000 = \\$2,835.63', '16.2'), ('FV = (1.04)^{10} \\times 1.09^{2.5} = x^{16.2}', None)]
    assert notes['blocks']['number taken out of a power'] == 1


def test_money_around_math_keeps_its_two_dollar_signs():
    # finance p. 457: "$5.91 \times 10 = $59.10" was made "\(5.91 \times 10 = \)59.10", both signs gone
    prose = '::: {#b01 .paragraph bbox="0 0 1 1"}\nyou received $5.91 \\times 10 = $59.10 in dividends, $5 and $10 stay.\n:::\n'
    mended = local_reader.form_repaired(prose, money=True)
    assert 'you received \\(\\$5.91 \\times 10 = \\$59.10\\) in dividends, $5 and $10 stay.' in mended
    assert local_reader.form_repaired(mended, money=True) == mended
    assert 'received \\(5.91 \\times 10 = \\)59.10' in local_reader.form_repaired(prose)  # /5 to /7 as they were


def test_code_is_told_by_label_prompt_or_as_output_after_code_and_keeps_its_lines():
    # finance p. 445/446: PP-DocLayoutV3 calls R lines `algorithm` or `text`; each became a paragraph, spacing collapsed
    page = {'blocks': [
        block('text', [190, 100, 900, 130], 'The R commands will be', index=1),
        block('text', [193, 150, 590, 183], '> a <- data.frame(SP500=6)', index=2),
        block('text', [194, 200, 322, 231], '4.839062', index=3),
        block('algorithm', [190, 260, 900, 340], 'Residuals:\n1   2   3\n-0.56   -0.51   -1.65', index=4),
        block('text', [190, 360, 400, 391], 'Call:', index=5),
        block('text', [190, 410, 900, 441], 'The output shows the slope.', index=6),
        block('text', [190, 460, 900, 491], 'Short end', index=7),  # after prose: never code
    ]}
    text, notes = local_reader.blocks_page(page, PAGE, 9)
    parsed = parse(text, 'markdown')
    assert parsed.valid, parsed.errors
    found = [(one.cls, one.attrs.get('kind'), one.body) for one in parsed.blocks]
    assert found == [('paragraph', None, 'The R commands will be'), ('code', 'repl', '> a <- data.frame(SP500=6)'),
                     ('code', 'console', '4.839062'), ('code', 'console', 'Residuals:\n1   2   3\n-0.56   -0.51   -1.65'),
                     ('code', 'console', 'Call:'), ('paragraph', None, 'The output shows the slope.'),
                     ('paragraph', None, 'Short end')]
    assert notes['converter'] == 'paddle-blocks-to-page1/9'
    assert all(one.cls != 'code' for one in parse(local_reader.blocks_page(page, PAGE, 8)[0], 'markdown').blocks)


def test_code_by_content_finds_spreadsheet_formulas_and_output_whatever_their_label():
    # held-out finance p. 401/412/438: a spreadsheet formula labelled a heading or a display formula and read as LaTeX,
    # R's output labelled a heading, a result centred under its formula
    page = {'blocks': [
        block('paragraph_title', [508, 100, 1175, 134], '=NORM.DIST(XVALUE, MEAN, STANDARD_DEV, TRUE)', index=1),
        block('text', [190, 150, 900, 220], 'For example, the mean salary is $60,000.', index=2),
        block('display_formula', [567, 240, 1116, 273], '\\[=NORM.DIST(55000,\\ 60000,\\ 7500,\\ TRUE)\\]', index=3),
        block('text', [725, 290, 962, 323], 'Result: 0.25249', index=4),
        block('display_formula', [619, 340, 1067, 440],
              '\\[\\begin{aligned}=CORREL\\left(C3:C14,B3:B14\\right):\\ 0.947\\\\=&SLOPE(C3:C14,B3:B14): 0.113\\end{aligned}\\]', index=5),
        block('algorithm', [192, 460, 323, 491], '> 10+3*7', index=6),
        block('paragraph_title', [197, 510, 293, 544], '[1] 31', index=7),
        block('paragraph_title', [190, 600, 700, 634], 'Most Calculations', index=8),  # after code but no output: a heading
        block('display_formula', [300, 700, 700, 740], '\\[x = y + 1\\]', index=9),
    ]}
    big = {'work': 'w', 'pdf_page': 3, 'width': 1688, 'height': 2184}
    text, notes = local_reader.blocks_page(page, big, 10)
    parsed = parse(text, 'markdown')
    assert parsed.valid, parsed.errors
    found = [(one.cls, one.attrs.get('kind'), one.body) for one in parsed.blocks]
    assert found[0] == ('code', 'console', '=NORM.DIST(XVALUE, MEAN, STANDARD_DEV, TRUE)')
    assert found[1][0] == 'paragraph'
    assert found[2] == ('code', 'console', '=NORM.DIST(55000, 60000, 7500, TRUE)')
    assert found[3] == ('code', 'console', 'Result: 0.25249')
    assert found[4] == ('code', 'console', '=CORREL(C3:C14,B3:B14): 0.947\n=SLOPE(C3:C14,B3:B14): 0.113')
    assert found[5] == ('code', 'repl', '> 10+3*7') and found[6] == ('code', 'console', '[1] 31')
    assert found[7] == ('heading', None, 'Most Calculations') and found[8][0] == 'formula'
    assert notes['converter'] == 'paddle-blocks-to-page1/10'
    assert [one.cls for one in parse(local_reader.blocks_page(page, big, 9)[0], 'markdown').blocks].count('code') == 1


def test_plain_code_takes_latex_off_and_keeps_printed_spaces():
    assert local_reader._plain_code('\\(= \\text{NORM.DIST(XVALUE, MEAN, STANDARD\\_DEV, TRUE)}\\)') == \
        '=NORM.DIST(XVALUE, MEAN, STANDARD_DEV, TRUE)'
    assert local_reader._plain_code('= \\text{SLOPE}(C3:C14,B3:B14): 0.113') == '=SLOPE(C3:C14,B3:B14): 0.113'


def test_assembly_11_mends_what_the_review_found_and_leaves_10_as_it_was():
    big = {'work': 'w', 'pdf_page': 3, 'width': 1688, 'height': 2184}

    def formulas(result, assembly):
        return [(one.cls, one.body, one.attrs.get('label')) for one in
                parse(local_reader.blocks_page(result, big, assembly)[0], 'markdown').blocks]

    # F3: two lines each with its own number are two formulas
    tagged = {'blocks': [block('display_formula', [300, 100, 700, 140], '\\[a=b \\tag{1}\\]', index=1),
                         block('display_formula', [300, 150, 700, 190], '\\[c=d \\tag{2}\\]', index=2)]}
    assert formulas(tagged, 11) == [('formula', 'a=b', '1'), ('formula', 'c=d', '2')]
    assert len(formulas(tagged, 10)) == 1  # /10 joined them and lost (2): kept as stored
    # F5: a derivation's line starting with "=" is no spreadsheet, and a numbered formula never code
    line = {'blocks': [block('display_formula', [300, 100, 700, 140], '\\[= E(R_p) - R_f\\]', index=1),
                       block('display_formula', [300, 300, 700, 340], '\\[=NPV(rate,C2:C9)\\]', index=2),
                       block('formula_number', [1400, 305, 1460, 335], '(7.3)', index=3)]}
    assert [item[0] for item in formulas(line, 11)] == ['formula', 'formula']
    assert formulas(line, 11)[1][2] == '7.3'
    assert formulas(line, 10)[0][0] == 'code'
    # F11: a power below 1, or one not at the line's end, is the formula's own
    root = {'blocks': [block('display_formula', [300, 100, 700, 140], '\\[\\sigma = 10,000^{0.5} = 100\\]', index=1)]}
    assert formulas(root, 11) == [('formula', '\\sigma = 10,000^{0.5} = 100', None)]
    # F9: a table the first reader left empty, read by the second
    empty = {'blocks': [block('table', [100, 400, 900, 600], '', index=1, second_html='<table><tr><td>a</td></tr></table>')]}
    assert [item[0] for item in formulas(empty, 11)] == ['table'] and formulas(empty, 10) == []
    # F16: a number never binds to the formula of the other column
    columns = {'blocks': [block('display_formula', [900, 100, 1600, 140], '\\[x = 1\\]', index=1),
                          block('formula_number', [780, 105, 830, 135], '(4)', index=2),
                          block('display_formula', [100, 300, 700, 340], '\\[y = 2\\]', index=3)]}
    assert formulas(columns, 11)[0][2] is None and formulas(columns, 10)[0][2] == '4'


def test_the_repair_never_pairs_dollars_across_a_sentence_or_a_cell_from_11():
    # F4: prose is one line, so a pair could span sentences; a table row is one line, so it could span cells
    prose = ('::: {#b01 .paragraph bbox="0 0 1 1"}\nThe cost is $5 per unit. Revenue = 10 \\times $3 here.\n:::\n'
             '::: {#b02 .table bbox="0 0 1 1"}\n<table><tr><td>$5</td><td>x_1</td><td>$6</td></tr></table>\n:::\n'
             '::: {#b03 .paragraph bbox="0 0 1 1"}\nthe constraint $0 \\leq f < 1$ holds\n:::\n')
    mended = local_reader.form_repaired(prose, money=True, bounded=True)
    assert 'The cost is $5 per unit. Revenue' in mended and '<td>$5</td><td>x_1</td><td>$6</td>' in mended
    assert 'the constraint \\(0 \\leq f < 1\\) holds' in mended  # an inequality is no boundary
    assert 'The cost is \\(\\$5 per unit.' in local_reader.form_repaired(prose, money=True)  # as /8 to /10 did


def test_plain_code_keeps_an_escaped_ampersand_from_11_and_cell_breaks_spare_all_math():
    assert local_reader._plain_code('\\[=A1\\&B1\\]', strict=True) == '=A1&B1'  # F12
    assert local_reader._plain_code('\\[=A1\\&B1\\]') == '=A1\\B1'  # /10 as stored
    cell = '<table><tr><td>$x \\neq y$ \\n z</td></tr></table>'  # F13
    assert '$x \\neq y$ <br> z' in local_reader._cell_breaks(cell, strict=True)


def test_two_zero_height_boxes_never_swap_for_ever():
    # F15: a box of no height at the same y as another made the order mending loop endlessly
    flat = {'blocks': [block('text', [100, 100, 600, 100], 'one', index=1), block('text', [100, 100, 600, 100], 'two', index=2)]}
    assert [one.body for one in parse(local_reader.blocks_page(flat, PAGE, 7)[0], 'markdown').blocks] == ['one', 'two']


@pytest.mark.readings
def test_every_stored_local_reading_is_built_again_byte_for_byte():
    # F17: an assembly's behaviour must never change under its number; every stored test reading of the pipeline is built
    # again from its stored answer with the assembly its record names, and its text must hash to the record's
    import hashlib
    import json
    from backend.configuration import data_paths
    from backend.conversion.reading import reading_cells, vision_batches
    from backend.conversion.store.reading_store import open_store
    runs = data_paths.FREE_WORKING / 'local_readers'
    if not runs.exists():
        pytest.skip('no local reader runs on this machine')
    store, manifests, built = open_store('free'), {}, 0
    for record in vision_batches.readings_of([name for name in reading_cells.TEST_READING_CELLS if 'PADDLE-' in name], store):
        converter = (record.get('conversion') or {}).get('converter') or ''
        number = converter.rsplit('/', 1)[-1]
        if not converter.startswith('paddle-blocks-to-page1/') or int(number) not in local_reader.ASSEMBLIES:
            continue
        if record['run'] not in manifests:
            manifests[record['run']] = {page['id']: page for page in
                                        json.loads((runs / record['run'] / 'gold' / 'manifest.json').read_text(encoding='utf-8'))['pages']}
        answer = json.loads(store.get_input(record['answer_sha256'], '.json').decode('utf-8'))
        text, _ = local_reader.blocks_page(answer, manifests[record['run']][f"{record['work']}_p{record['pdf_page']:04d}"], int(number))
        assert hashlib.sha256(text.encode('utf-8')).hexdigest() == record['text_sha256'], (record['cell'], record['pdf_page'])
        built += 1
    assert built > 0


def test_a_code_blocks_dollars_stay_as_read():
    shell = '::: {#b01 .code kind=repl bbox="0 0 1 1"}\n> model$coef_1 + x$a_b$\n:::\n'
    assert local_reader.form_repaired(shell, money=True, code_as_read=True) == shell
    assert local_reader.form_repaired(shell) != shell  # before /9 the pairing reached into code


def test_every_assembly_number_is_known_and_an_unknown_one_refused():
    assert sorted(local_reader.ASSEMBLIES) == [2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
    with pytest.raises(ValueError):
        local_reader.blocks_page(RESULT, PAGE, 4)


def test_prose_keeps_its_money_sign_and_an_unknown_label_is_kept_as_other():
    text, _ = local_reader.blocks_page(RESULT, PAGE)
    page = parse(text, 'markdown', Expected('w', 3, (1000, 1400)))
    assert '$1,000' in page.block('b04').body
    other = next(one for one in page.blocks if one.cls == 'other')
    assert other.attrs['why'] == 'layout label mystery'
    assert next(one for one in page.blocks if one.cls == 'figure').attrs['kind'] == 'other'


def test_assembly_12_takes_a_prose_block_s_words_from_a_born_digital_layer_and_lists_the_change(monkeypatch):
    """16.a: the layer is asked for once per page; a paragraph inside the bound takes its words, a table never does, and
    the notes name the layer's state and each change."""
    from backend.conversion.checks.page_checks import LayerWord
    from backend.conversion.reading import prose_from_layer

    printed = 'The firm shall keep records under Article 65 of this Regulation for five years'.split()
    words = tuple(LayerWord(token, (10.0 + 20 * at, 160.0, 28.0 + 20 * at, 180.0), 'Times', 1) for at, token in enumerate(printed))
    monkeypatch.setattr(prose_from_layer, 'layer_for', lambda page: (prose_from_layer.Layer(words, 1.0, 1.0), 'born-digital'))
    result = {'blocks': [
        block('text', [0, 150, 1000, 190], 'The firm shall keep records under Articles 65 of this Regulation for five years'),
        block('table', [100, 400, 900, 600], '<fcel>Articles 65<nl>', html_from_raw='<table><tr><td>Articles 65</td></tr></table>'),
    ]}
    text, notes = local_reader.blocks_page(result, PAGE, 12)
    assert 'records under Article 65 of this Regulation' in text and '<td>Articles 65</td>' in text
    assert notes['converter'] == 'paddle-blocks-to-page1/12' and notes['layer'] == 'born-digital'
    assert notes['prose_from_layer'] == {'b01': [{'read': 'Articles', 'layer': 'Article'}]}
    text_11, notes_11 = local_reader.blocks_page(result, PAGE, 11)
    assert 'under Articles 65' in text_11 and 'prose_from_layer' not in notes_11


def test_assembly_13_also_mends_a_footnote_written_as_other_and_a_table_cell_s_word(monkeypatch):
    """20.a: a footnote the assembly cannot part from its label stays `other`, and from /13 it takes the layer's words as
    prose does; a table's words are taken one for one inside their cells, the number beside them never."""
    from backend.conversion.checks.page_checks import LayerWord
    from backend.conversion.reading import prose_from_layer

    note = '1 Directive 2004/109/EC of the European Parliament and of the Council of 15 December 2004'.split()
    cells = 'Client orders received by the firm Article 65 and 66 of this Regulation'.split()
    words = tuple(LayerWord(token, (10.0 + 20 * at, 1210.0, 28.0 + 20 * at, 1230.0), 'Times', 1) for at, token in enumerate(note)) \
        + tuple(LayerWord(token, (110.0 + 20 * at, 450.0, 128.0 + 20 * at, 470.0), 'Times', 2) for at, token in enumerate(cells))
    monkeypatch.setattr(prose_from_layer, 'layer_for', lambda page: (prose_from_layer.Layer(words, 1.0, 1.0), 'born-digital'))
    table = ('<table><tr><td>Client orders received by the firm</td><td>Articles 65 and 66 of this Regulation</td></tr>'
             '</table>')
    result = {'blocks': [
        block('table', [100, 400, 900, 600], '<fcel>…', html_from_raw=table),
        block('footnote', [0, 1200, 1000, 1240],
              '(i) Directive 2004/109/EC of the European Parliament and of the Council of 15 December 2004'),
    ]}
    text_12, _ = local_reader.blocks_page(result, PAGE, 12)
    assert 'Articles 65' in text_12 and '(i) Directive' in text_12
    text, notes = local_reader.blocks_page(result, PAGE, 13)
    assert '<td>Article 65 and 66 of this Regulation</td>' in text and '(1) Directive' in text
    assert notes['prose_from_layer'] == {'b01': [{'read': 'Articles', 'layer': 'Article'}],
                                         'b02': [{'read': '(i)', 'layer': '1'}]}
