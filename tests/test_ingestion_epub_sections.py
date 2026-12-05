"""The EPUB route (decision 123.a): the spine in reading order, cut at headings, images kept where they stand."""

import json
import sys
import zipfile

from backend.ingestion.clean_sections import epub_formulas, epub_sections
from backend.ingestion.clean_sections.epub_sections import IMAGE_MARK, load_epub_sections

CONTAINER = ('<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
             '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')


def package(nav: bool = True) -> str:
    navigation = ('<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>' if nav else
                  '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>')
    return ('<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0"><metadata '
            'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>An Invented Book</dc:title></metadata><manifest>'
            f'{navigation}<item id="c1" href="text/ch1.xhtml" media-type="application/xhtml+xml"/>'
            '<item id="c2" href="text/ch%202.xhtml" media-type="application/xhtml+xml"/>'
            '<item id="note" href="text/note.xhtml" media-type="application/xhtml+xml"/>'
            '<item id="img" href="images/eq.png" media-type="image/png"/></manifest>'
            '<spine><itemref idref="c1"/><itemref idref="note" linear="no"/><itemref idref="c2"/></spine></package>')


NAV = ('<html xmlns:epub="http://www.idpf.org/2007/ops"><body><nav epub:type="toc"><ol>'
       '<li><a href="text/ch1.xhtml">Chapter One</a></li><li><a href="text/ch%202.xhtml#start">Chapter Two</a></li>'
       '</ol></nav></body></html>')
NCX = ('<?xml version="1.0"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/"><navMap>'
       '<navPoint id="p1"><navLabel><text>Chapter One</text></navLabel><content src="text/ch1.xhtml"/></navPoint>'
       '<navPoint id="p2"><navLabel><text>Chapter Two</text></navLabel><content src="text/ch%202.xhtml#start"/></navPoint>'
       '</navMap></ncx>')
CHAPTER_ONE = ('<html><body><h1>Chapter One</h1><p>The return is <img src="../images/eq.png" alt="eq1"/> per year.</p>'
               '<div class="tx">A paragraph set as a div.</div><div class="figure"><img src="../images/eq.png" alt=""/></div>'
               '<h2 id="sub">A Subsection</h2><p>Its text.</p></body></html>')
CHAPTER_TWO = '<html><body><p id="start">A chapter without a heading of its own.</p></body></html>'
NOTE = '<html><body><p>A note outside the reading order.</p></body></html>'


def an_epub(tmp_path, nav: bool = True):
    path = tmp_path / 'invented_book.epub'
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('mimetype', 'application/epub+zip')
        archive.writestr('META-INF/container.xml', CONTAINER)
        archive.writestr('OEBPS/content.opf', package(nav))
        archive.writestr('OEBPS/nav.xhtml' if nav else 'OEBPS/toc.ncx', NAV if nav else NCX)
        archive.writestr('OEBPS/text/ch1.xhtml', CHAPTER_ONE)
        archive.writestr('OEBPS/text/ch 2.xhtml', CHAPTER_TWO)
        archive.writestr('OEBPS/text/note.xhtml', NOTE)
        archive.writestr('OEBPS/images/eq.png', b'\x89PNG')
    return path


def test_the_spine_is_read_in_order_cut_at_headings_and_named_by_the_navigation(tmp_path):
    sections = load_epub_sections(an_epub(tmp_path), 'invented')
    assert [item.section.heading_path for item in sections] == [['Chapter One'], ['Chapter One', 'A Subsection'], ['Chapter Two']]
    assert [item.section.ordinal for item in sections] == [0, 1, 2]
    assert sections[1].section.url == 'invented_book.epub/OEBPS/text/ch1.xhtml#sub'
    assert sections[2].section.text == 'A chapter without a heading of its own.'  # its label from the navigation, its file's space unquoted
    assert all('outside the reading order' not in item.section.text for item in sections)  # linear="no" is left out


def test_a_paragraph_set_as_a_div_is_read(tmp_path):
    assert 'A paragraph set as a div.' in load_epub_sections(an_epub(tmp_path), 'invented')[0].section.text


def test_an_image_keeps_its_place_as_a_mark_and_is_listed_with_its_file(tmp_path):
    # 18 Nov: in several books the formulas are images; a route of text alone would lose them without a word
    first = load_epub_sections(an_epub(tmp_path), 'invented')[0]
    assert first.section.text.count(IMAGE_MARK) == 2 and f'The return is {IMAGE_MARK} per year.' in first.section.text
    assert [(image.href, image.alt, image.inline) for image in first.images] == [
        ('OEBPS/images/eq.png', 'eq1', True), ('OEBPS/images/eq.png', '', False)]


def test_the_search_server_serves_an_epub_by_section_and_never_ranks_by_its_image_marks(tmp_path, monkeypatch):
    from backend.search import search_server

    pages = search_server.epub_pages('invented', an_epub(tmp_path), [])
    assert [(page.page, page.route, page.section) for page in pages] == [
        ('s1', 'epub, parsed by section', 'Chapter One'), ('s2', 'epub, parsed by section', 'Chapter One > A Subsection'),
        ('s3', 'epub, parsed by section', 'Chapter Two')]
    assert IMAGE_MARK in pages[0].text and 'image' not in pages[0].words


def test_an_epub_serves_its_legacy_work_and_a_stand_in_serves_only_when_the_list_names_its_work(tmp_path, monkeypatch):
    # the operator, 22 Nov: a stand-in EPUB of a listed work serves it; one the list does not name stays beside it
    from backend.search import search_server

    for name in ('book_of_a.epub', 'new_book.epub', 'old_book__replacement.epub', 'other_book__replacement.epub',
                 'book_of_b.pdf'):
        (tmp_path / name).write_bytes(b'')
    monkeypatch.setattr(search_server, 'LICENSED_ARCHIVE', tmp_path)
    monkeypatch.setattr(search_server, 'stand_in_rule', lambda: ('__replacement', ['old']))
    found = search_server.licensed_epubs({'a': 'book_of_a', 'b': 'book_of_b', 'old': 'old_book', 'other': 'other_book'})
    assert {key: path.name for key, path in found.items()} == {
        'a': 'book_of_a.epub', 'new_book': 'new_book.epub', 'old': 'old_book__replacement.epub'}


def test_an_epub_2_book_is_named_by_its_ncx(tmp_path):
    sections = load_epub_sections(an_epub(tmp_path, nav=False), 'invented')
    assert [item.section.heading_path[0] for item in sections] == ['Chapter One', 'Chapter One', 'Chapter Two']


def test_the_route_is_versioned():
    assert epub_sections.LOADER_VERSION >= 2


def test_a_heading_set_as_a_styled_paragraph_cuts_the_chapter_but_a_table_header_does_not(tmp_path, monkeypatch):
    """82.a: one book set its subheadings as <p class="heading-3">; read as text, each chapter was one section."""
    styled = ('<html><body><h1>Chapter One</h1><p class="Body-Text">Opening words.</p>'
              '<p class="heading-3">Position sizing</p><p class="Body-Text">How large a position is.</p>'
              '<p class="Table-header">Instrument</p><p class="Heading-6">A deeper level</p><p class="Body-Text">More.</p></body></html>')
    monkeypatch.setattr(sys.modules[__name__], 'CHAPTER_ONE', styled)
    paths = [item.section.heading_path for item in load_epub_sections(an_epub(tmp_path), 'invented')][:3]
    assert paths == [['Chapter One'], ['Chapter One', 'Position sizing'], ['Chapter One', 'Position sizing', 'A deeper level']]
    assert epub_sections.heading_level(['heading-3']) == 3 and epub_sections.heading_level(['h1']) == 1
    assert epub_sections.heading_level(['Heading-6']) == 4  # the walker cuts at h1 to h4
    assert epub_sections.heading_level(['heading']) == 3
    assert not any(epub_sections.heading_level([name]) for name in ('Table-header', 'table_head', 'box_head', 'header', 'headings'))


def test_an_overlong_section_is_split_at_its_paragraphs_and_keeps_its_place():
    from backend.ingestion.sections import Section

    long = Section('book', 4, ['Chapter Two'], '\n'.join(f'Paragraph {n} ' + 'word ' * 40 for n in range(20)), url='b.epub/c2.xhtml')
    parts = epub_sections.split_long(long, limit=1_000)
    assert len(parts) > 1 and all(len(part.text) <= 1_000 for part in parts)
    assert '\n'.join(part.text for part in parts) == long.text  # nothing lost, nothing doubled, cut only at a paragraph's edge
    assert all(part.heading_path == ['Chapter Two'] and part.url == 'b.epub/c2.xhtml' for part in parts)
    assert epub_sections.split_long(long, limit=10 ** 6) == [long]


def test_a_section_gives_its_blocks_one_per_line_with_kinds_runs_and_cells(tmp_path, monkeypatch):
    """83.a: the same cut, each section with its blocks, so a view sets it as the book does without taking its markup."""
    chapter = ('<html><body><h1>Chapter One</h1><p>A <strong>bold</strong> and an <em>italic</em> word, x<sup>2</sup>.</p>'
               '<ol><li>First step</li><li>Second step</li></ol>'
               '<table><tr><th>Instrument</th><th>Risk</th></tr><tr><td>Gold</td><td></td></tr></table>'
               '<blockquote><p>A quoted line.</p></blockquote></body></html>')
    monkeypatch.setattr(sys.modules[__name__], 'CHAPTER_ONE', chapter)
    plain = load_epub_sections(an_epub(tmp_path), 'invented')
    rich = load_epub_sections(an_epub(tmp_path), 'invented', with_blocks=True)
    assert [item.section.text for item in plain] == [item.section.text for item in rich]  # the same sections, the same text
    assert all(item.section.blocks is None for item in plain)
    first = rich[0].section
    assert [block['text'] for block in first.blocks] == first.text.split('\n')  # one block per line
    assert [block['kind'] for block in first.blocks] == ['paragraph', 'list_item', 'list_item', 'row', 'row', 'quote']
    assert first.blocks[0]['runs'] == [{'text': 'A ', 'style': None}, {'text': 'bold', 'style': 'bold'},
                                       {'text': ' and an ', 'style': None}, {'text': 'italic', 'style': 'italic'},
                                       {'text': ' word, x', 'style': None}, {'text': '2', 'style': 'sup'},
                                       {'text': '.', 'style': None}]
    assert first.blocks[1]['numbered'] is True
    header, row = first.blocks[3]['cells'], first.blocks[4]['cells']
    assert [(cell['text'], cell['header']) for cell in header] == [('Instrument', True), ('Risk', True)]
    assert [cell['text'] for cell in row] == ['Gold', '']  # an empty cell kept, so the grid stands


def test_a_split_section_carries_its_blocks_with_its_lines():
    from backend.ingestion.sections import Section

    lines = [f'Paragraph {n} ' + 'word ' * 40 for n in range(20)]
    long = Section('book', 0, ['Chapter'], '\n'.join(lines), blocks=[{'kind': 'paragraph', 'text': line} for line in lines])
    parts = epub_sections.split_long(long, limit=1_000)
    assert all([block['text'] for block in part.blocks] == part.text.split('\n') for part in parts)


def test_a_classed_span_styles_its_run_as_a_tag_would(tmp_path, monkeypatch):
    """83.a, F1: one export sets its emphasis in classed spans and never in <em>; a "subtitle" class names no subscript."""
    chapter = ('<html><body><h1>Chapter One</h1><p>A <span class="Strong-NEW">strong</span> word, an '
               '<span class="Emphasis">emphasised</span> one, x<span class="Superscript">2</span> and '
               '<span class="subtitle">a subtitle</span>.</p></body></html>')
    monkeypatch.setattr(sys.modules[__name__], 'CHAPTER_ONE', chapter)
    runs = load_epub_sections(an_epub(tmp_path), 'invented', with_blocks=True)[0].section.blocks[0]['runs']
    assert [(run['text'], run['style']) for run in runs if run['style']] == [('strong', 'bold'), ('emphasised', 'italic'), ('2', 'sup')]
    assert any('a subtitle' in run['text'] and run['style'] is None for run in runs)


def chapter_blocks(tmp_path, monkeypatch, body: str) -> list:
    monkeypatch.setattr(sys.modules[__name__], 'CHAPTER_ONE', f'<html><body><h1>Chapter One</h1>{body}</body></html>')
    return load_epub_sections(an_epub(tmp_path), 'invented', with_blocks=True)


def test_no_text_is_dropped_minor_headings_captions_and_loose_text_are_read(tmp_path, monkeypatch):
    """Loader 4 (the EPUB review of 5 Dec 2026): an h5 or h6, a table's caption, text standing in a div beside a block and a
    note set as an aside were dropped (up to 1.8 % of a book's words). Each is read where it stands."""
    sections = chapter_blocks(tmp_path, monkeypatch,
                              '<div class="tx">A definition of a <i>heron</i> as:<div class="quote"><div>Standing still.</div></div>'
                              ' and after it.</div>'
                              '<div data-type="example"><h5>Example 1-1. Counting herons</h5><pre>count = 0</pre></div>'
                              '<table><caption>Table 1. Herons by year</caption><tr><td>2025</td><td>4</td></tr></table>'
                              '<aside class="noteEntry"><sup>1</sup> A note on herons.</aside>'
                              '<div><h5 class="heading3">Wading birds</h5><p>Their text.</p><h6>Smaller still</h6><p>More.</p></div>')
    text = '\n'.join(item.section.text for item in sections)
    for words in ('A definition of a heron as:', 'Standing still.', 'and after it.', 'Example 1-1. Counting herons',
                  'Table 1. Herons by year', '1 A note on herons.'):
        assert words in text
    first = sections[0].section
    assert first.text.split('\n')[:3] == ['A definition of a heron as:', 'Standing still.', 'and after it.']  # in its order
    kinds = {block['text']: block['kind'] for block in first.blocks}
    assert kinds['Example 1-1. Counting herons'] == 'caption' and kinds['Table 1. Herons by year'] == 'caption'
    assert [item.section.heading_path[-1] for item in sections[1:3]] == ['Wading birds', 'Smaller still']  # h5, h6: headings
    assert sections[2].section.heading_path == ['Chapter One', 'Wading birds', 'Smaller still']  # heading3 above an h4


def test_a_nested_list_reads_each_item_as_a_line_with_its_depth(tmp_path, monkeypatch):
    """Loader 4: a list inside a list item ran into its parent's line ("Research How do you … How do you …"); each item is
    a line of its own with its depth, and a list inside a table cell stays the cell's, read once."""
    first = chapter_blocks(tmp_path, monkeypatch,
                           '<ol><li>Research<ul><li>Where do ideas come from?</li><li>How are they tested?</li></ul></li>'
                           '<li>Data</li></ol><table><tr><td>A cell <ul><li>with a list</li></ul></td></tr></table>')[0].section
    assert first.text.split('\n') == ['Research', 'Where do ideas come from?', 'How are they tested?', 'Data',
                                      'A cell with a list']
    items = [(block['text'], block['level'], block['numbered']) for block in first.blocks if block['kind'] == 'list_item']
    assert items == [('Research', 1, True), ('Where do ideas come from?', 2, False), ('How are they tested?', 2, False),
                     ('Data', 1, True)]
    assert [run['text'] for run in first.blocks[0]['runs']] == ['Research']  # the parent's runs without its list


def test_code_keeps_its_lines_in_pre_and_in_a_paragraph_set_as_code(tmp_path, monkeypatch):
    """Loader 4: a listing's line breaks and indentation reach the view (its runs), while its line in the section's text,
    which the search reads, stays as before; one book sets its listings as <p class="programlisting"> with <br/>."""
    first = chapter_blocks(tmp_path, monkeypatch,
                           '<pre><code class="k">for</code> heron <code class="k">in</code> herons:\n    wade(heron)\n</pre>'
                           '<p class="programlisting">class Heron {<br/>\xa0\xa0\xa0wade();<br/>}</p>')[0].section
    assert [block['kind'] for block in first.blocks] == ['code', 'code']
    assert first.text.split('\n') == ['for heron in herons: wade(heron)', 'class Heron { wade(); }']
    assert [run['text'] for run in first.blocks[0]['runs']] == ['for heron in herons:\n    wade(heron)']
    assert [run['text'] for run in first.blocks[1]['runs']] == ['class Heron {\n   wade();\n}']


def test_a_cell_carries_its_row_span_and_a_typed_bullet_makes_a_list_item(tmp_path, monkeypatch):
    first = chapter_blocks(tmp_path, monkeypatch,
                           '<table><tr><td rowspan="2">Grey</td><td colspan="2">4</td></tr><tr><td>5</td><td>6</td></tr></table>'
                           '<p class="bullet">• Herons wade.</p><p>– A quote\'s source, no list.</p>')[0].section
    spans = [(cell['text'], cell['colspan'], cell['rowspan']) for cell in first.blocks[0]['cells']]
    assert spans == [('Grey', 1, 2), ('4', 2, 1)]
    bullet, source = first.blocks[2], first.blocks[3]
    assert (bullet['kind'], bullet['numbered'], bullet['level'], bullet['text']) == ('list_item', False, 1, '• Herons wade.')
    assert [run['text'] for run in bullet['runs']] == ['Herons wade.']  # the view draws the bullet; the text keeps it
    assert source['kind'] == 'paragraph'


def test_an_inline_element_holding_paragraphs_leaves_them_paragraphs(tmp_path, monkeypatch):
    """One conversion wraps a chapter's paragraphs in an <i>; read as loose text it became a single line of 83,000
    characters. The paragraphs stay paragraphs, and loose text beside them is still read."""
    first = chapter_blocks(tmp_path, monkeypatch, '<i class="wrap"><p>First heron.</p>Loose words.<p>Second heron.</p></i>')[0].section
    assert first.text.split('\n') == ['First heron.', 'Loose words.', 'Second heron.']


def test_a_formula_kept_as_mathml_is_its_latex_in_place_of_its_image(tmp_path, monkeypatch):
    """Loader 5 (84.a): one publisher keeps each formula image's MathML in a comment beside it, another sets MathML live with
    a spoken alt text. Where the round trip holds, the formula is its LaTeX, a run of style math, and its image no image of
    the section; the verdicts are kept in the cache, so a second load verifies nothing."""
    cache = tmp_path / 'formulas.json'
    body = ('<p>The weight <img src="../images/eq.png" alt="images"/><!--<math display="inline" '
            'xmlns="http://www.w3.org/1998/Math/MathML"><msub><mi>w</mi><mi>i</mi></msub></math>--> of asset i.</p>'
            '<p>Spoken: <math alttext="w sub i" display="block"><msup><mi>e</mi><mn>2</mn></msup></math></p>'
            '<p>Unread <img src="../images/eq.png" alt="eq"/> stays an image.</p>')
    monkeypatch.setattr(sys.modules[__name__], 'CHAPTER_ONE', f'<html><body><h1>Chapter One</h1>{body}</body></html>')
    first = load_epub_sections(an_epub(tmp_path), 'invented', with_blocks=True, formula_cache=cache)[0]
    assert first.section.text.split('\n') == ['The weight \\(w_i\\) of asset i.', 'Spoken: \\[ e^2 \\]',
                                              f'Unread {IMAGE_MARK} stays an image.']
    assert first.formulas == 2 and [image.alt for image in first.images] == ['eq']
    runs = first.section.blocks[0]['runs']
    assert [(run['text'], run['style']) for run in runs] == [('The weight ', None), ('\\(w_i\\)', 'math'), (' of asset i.', None)]
    stored = json.loads(cache.read_text(encoding='utf-8'))
    assert stored['converter'] == epub_formulas.CONVERTER_VERSION and len(stored['formulas']) == 2

    def no_check(items):
        raise AssertionError('verified again')

    monkeypatch.setattr(epub_formulas, 'verify', no_check)
    again = load_epub_sections(an_epub(tmp_path), 'invented', formula_cache=cache)[0]
    assert again.section.text == first.section.text


def test_a_formula_whose_round_trip_fails_keeps_its_image(tmp_path, monkeypatch):
    body = ('<p>Price <img src="../images/eq.png" alt="images"/><!--<math><mi>x</mi></math>--> here.</p>')
    monkeypatch.setattr(sys.modules[__name__], 'CHAPTER_ONE', f'<html><body><h1>Chapter One</h1>{body}</body></html>')
    monkeypatch.setattr(epub_formulas, 'verify', lambda items: [False for _ in items])
    first = load_epub_sections(an_epub(tmp_path), 'invented', formula_cache=None)[0]
    assert first.section.text == f'Price {IMAGE_MARK} here.' and first.formulas == 0 and len(first.images) == 1


def test_a_link_inside_the_book_names_its_block_and_a_note_mark_its_note(tmp_path, monkeypatch):
    """88.a: a footnote's mark leads to the note and carries its text, for a hover; the note's own mark leads back and carries
    none; a cross reference leads to a heading's section; a link to the web stays plain text. Where a mark and its note's
    number differ (i and 1), the note's container says it is one."""
    body = ('<p>Herons wade<a href="#n1"><sup>1</sup></a> and stand<a href="#n2"><sup>i</sup></a>; '
            'see <a href="ch%202.xhtml#start">the next chapter</a> or <a href="https://example.org/#x">the web</a>.</p>'
            '<h2 id="notes">Notes</h2><p id="n1"><a href="#back1">1</a> Herons are birds.</p>'
            '<aside class="noteEntry" id="n2"><sup>1</sup> Herons stand still.</aside>')
    monkeypatch.setattr(sys.modules[__name__], 'CHAPTER_ONE', f'<html><body><h1>Chapter One</h1>{body}</body></html>')
    sections = load_epub_sections(an_epub(tmp_path), 'invented', with_blocks=True, formula_cache=None)
    runs = {run['text']: run for run in sections[0].section.blocks[0]['runs']}
    assert runs['1']['link'] == {'label': 's2', 'block': 0} and runs['1']['note'] == '1 Herons are birds.'
    assert runs['i']['link'] == {'label': 's2', 'block': 1} and runs['i']['note'] == '1 Herons stand still.'
    assert runs['the next chapter']['link'] == {'label': 's3', 'block': 0} and 'note' not in runs['the next chapter']
    assert all('link' not in run and 'href' not in run for text, run in runs.items() if 'web' in text)
    back = sections[1].section.blocks[0]['runs'][0]
    assert back['text'] == '1' and 'link' not in back  # its target is no id the book holds: plain text
    plain = load_epub_sections(an_epub(tmp_path), 'invented', formula_cache=None)
    assert [item.section.text for item in plain] == [item.section.text for item in sections]  # the text is the same


def test_a_proofs_running_heads_and_margin_marks_are_dropped_only_where_its_stamp_stands(tmp_path, monkeypatch):
    """2.a (the operator, 5 Dec): a typesetter's proof converted to an EPUB keeps each page's running head and the margin
    mark "k" as paragraphs; they are dropped where the document carries the proof's stamp, and nowhere else."""
    head = ('<p>Trim Size: 6in x 9in</p><p>Heron123456</p><p>c05.tex</p><p>V1 - 03/15/2021</p><p>10:23am</p>'
            '<p>Page 141</p><p>k</p>')
    body = f'<p>Herons wade.</p>{head}<p>They stand still.</p><p>k</p>'
    monkeypatch.setattr(sys.modules[__name__], 'CHAPTER_ONE', f'<html><body><h1>Chapter One</h1>{body}</body></html>')
    assert load_epub_sections(an_epub(tmp_path), 'invented')[0].section.text == 'Herons wade.\nThey stand still.'
    unstamped = '<p>Herons wade.</p><p>Page 141</p><p>k</p>'
    monkeypatch.setattr(sys.modules[__name__], 'CHAPTER_ONE', f'<html><body><h1>Chapter One</h1>{unstamped}</body></html>')
    assert load_epub_sections(an_epub(tmp_path), 'invented')[0].section.text == 'Herons wade.\nPage 141\nk'


def test_a_formula_read_from_its_image_and_confirmed_stands_in_its_place(tmp_path, monkeypatch):
    """84.a step 2 (3.a): where a book keeps no MathML, a formula read from its image and confirmed (two readers agree, or
    the judge passed it) is served in the image's place, by the image's sha256, inline or as a block as the image stood;
    its run says it was read; an image the store does not hold, or holds unconfirmed, stays an image."""
    import hashlib

    body = ('<p>The return <img src="../images/eq.png" alt="eq"/> per year.</p><div><img src="../images/eq.png" alt=""/></div>')
    monkeypatch.setattr(sys.modules[__name__], 'CHAPTER_ONE', f'<html><body><h1>Chapter One</h1>{body}</body></html>')
    store = tmp_path / 'read.json'
    digest = hashlib.sha256(b'\x89PNG').hexdigest()
    store.write_text(json.dumps({'formulas': {digest: {'latex': 'r_t', 'how': 'two readers agree'}}}), encoding='utf-8')
    first = load_epub_sections(an_epub(tmp_path), 'invented', with_blocks=True, formula_cache=None, read_store=store)[0]
    assert first.section.text.split('\n')[:2] == ['The return \\(r_t\\) per year.', '\\[ r_t \\]']
    assert (first.formulas, first.formulas_read, len(first.images)) == (0, 2, 0)
    run = next(run for run in first.section.blocks[0]['runs'] if run['style'] == 'math')
    assert run['read'] is True
    store.write_text(json.dumps({'formulas': {digest: {'latex': 'r_t', 'how': 'one reader said so'}}}), encoding='utf-8')
    plain = load_epub_sections(an_epub(tmp_path), 'invented', formula_cache=None, read_store=store)[0]
    assert plain.formulas_read == 0 and len(plain.images) == 2
