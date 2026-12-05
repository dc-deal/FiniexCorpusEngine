"""The licensed EPUB works in the diagnostics (decision 123.a, the operator's P1.a, 18 Nov): an outline and sections as the
librarian serves them, each image where its mark stood, read from the EPUB's zip. Every test takes the invented EPUB the
core's own tests build: no licensed text, image or title stands here."""

import hashlib
import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_diagnostics_app import LOCAL, a_licensed_export
from test_ingestion_epub_sections import an_epub

from backend.diagnostics import epub_works, readings, sources, stamps, unread_pages
from backend.diagnostics.app import create_app
from backend.diagnostics.html_works import HtmlChunk
from backend.ingestion.clean_sections.epub_sections import IMAGE_MARK, load_epub_sections
from backend.search import search_server

KEY = 'invented'


@pytest.fixture
def served(monkeypatch, tmp_path):
    """The invented EPUB as the one licensed EPUB work, beside the invented licensed export, with a catalog that lists it by
    its file; a provenance mark that strips one of its lines. Each test cuts it afresh."""
    path = an_epub(tmp_path)
    monkeypatch.setattr(epub_works, '_cut', {})
    monkeypatch.setattr(epub_works, 'epubs', lambda: {KEY: path})
    monkeypatch.setattr(search_server, 'stamps', lambda: ['a paragraph set as a div'])
    store = a_licensed_export(tmp_path / 'export')
    store.catalog = tmp_path / 'catalog.json'
    store.catalog.write_text(json.dumps({'sources': [{'id': 'invented_book', 'file': path.name, 'title': 'An Invented Book',
                                                      'format': 'epub', 'licence': 'private copy (licensed)'}]}), encoding='utf-8')
    monkeypatch.setattr(readings, 'licensed_readings', lambda: store)
    return path, TestClient(create_app(), base_url=LOCAL)


@pytest.fixture(autouse=True)
def export_folder(tmp_path):
    (tmp_path / 'export').mkdir()


@pytest.mark.corpus
@pytest.mark.readings
def test_an_epub_work_has_its_outline_and_sections_labelled_as_the_librarian_labels_them(served):
    path, client = served
    work = client.get(f'/api/licensed/epub/{KEY}').json()
    assert (work['title'], work['file'], work['route'], work['sections'], work['images'], work['licence']) == (
        'An Invented Book', path.name, 'epub, parsed by section', 3, 2, 'private copy (licensed)')
    # the labels a search hit names: the librarian's own pages of this EPUB
    pages = search_server.epub_pages(KEY, path, search_server.stamps())
    assert [row['label'] for row in work['rows']] == [page.page for page in pages] == ['s1', 's2', 's3']
    assert [(row['heading_path'], row['images']) for row in work['rows']] == [
        ('Chapter One', 2), ('Chapter One > A Subsection', 0), ('Chapter Two', 0)]
    titles = {node['title']: node for node in work['outline']}
    assert titles['A Subsection']['parent'] == titles['Chapter One']['id'] and titles['Chapter One']['last'] == 's2'


@pytest.mark.corpus
@pytest.mark.readings
def test_a_section_gives_its_text_in_runs_each_image_where_its_mark_stood(served):
    _, client = served
    section = client.get(f'/api/licensed/epub/{KEY}/sections/s1').json()
    assert (section['work_title'], section['heading_path'], section['previous'], section['next']) == (
        'An Invented Book', 'Chapter One', None, 's2')
    assert section['place'] == 'OEBPS/text/ch1.xhtml'
    kinds = [(part['kind'], (part['image'] or {}).get('inline')) for part in section['parts']]
    assert kinds == [('text', None), ('image', True), ('text', None), ('image', False)]
    text = ''.join(part['text'] for part in section['parts'] if part['kind'] == 'text')
    assert 'The return is ' in text and ' per year.' in text and IMAGE_MARK not in text
    # the line the provenance list marks is stripped, as the librarian strips it
    assert 'A paragraph set as a div.' not in text
    assert [part['image']['alt'] for part in section['parts'] if part['kind'] == 'image'] == ['eq1', '']
    assert client.get(f'/api/licensed/epub/{KEY}/sections/s3').json()['next'] is None
    assert client.get(f'/api/licensed/epub/{KEY}/sections/s9').status_code == 404


@pytest.mark.corpus
@pytest.mark.readings
def test_a_section_serves_its_blocks_for_the_readable_view_each_image_at_its_mark(served):
    _, client = served
    section = client.get(f'/api/licensed/epub/{KEY}/sections/s1').json()
    # 83.a: the core's blocks gathered for the view; the line the provenance list marks stripped, as the text's is
    kinds = [group['kind'] for group in section['blocks']]
    assert kinds == ['paragraph', 'image']
    runs = section['blocks'][0]['lines'][0]['runs']
    assert [(run['text'], (run['image'] or {}).get('alt')) for run in runs] == [('The return is ', None), (None, 'eq1'), (' per year.', None)]
    assert section['blocks'][1]['lines'][0]['image']['inline'] is False
    assert 'A paragraph set as a div.' not in str(section['blocks'])
    # the same images as the parts, in the same order
    assert [part['image']['href'] for part in section['parts'] if part['kind'] == 'image'] == [
        runs[1]['image']['href'], section['blocks'][1]['lines'][0]['image']['href']]


def test_blocks_are_gathered_into_lists_tables_and_term_lists_and_a_stamped_line_never_shifts_an_image():
    images = [epub_works.EpubImage(href=f'{name}.png', alt=name, inline=inline) for name, inline in (('a', True), ('b', False), ('c', True))]
    blocks = [
        {'kind': 'paragraph', 'text': f'x {IMAGE_MARK} y', 'runs': [{'text': 'x ', 'style': None}, {'text': f'{IMAGE_MARK} y', 'style': 'italic'}]},
        {'kind': 'paragraph', 'text': f'a stamped line {IMAGE_MARK}', 'runs': [{'text': f'a stamped line {IMAGE_MARK}', 'style': None}]},
        {'kind': 'list_item', 'text': 'one', 'runs': [{'text': 'one', 'style': None}], 'numbered': True},
        {'kind': 'list_item', 'text': 'two', 'runs': [{'text': 'two', 'style': 'bold'}], 'numbered': True},
        {'kind': 'list_item', 'text': 'bullet', 'runs': [{'text': 'bullet', 'style': None}], 'numbered': False},
        {'kind': 'row', 'text': 'h', 'cells': [{'text': 'h', 'header': True, 'runs': [{'text': 'h', 'style': None}], 'colspan': 2}]},
        {'kind': 'row', 'text': f'v | {IMAGE_MARK}', 'cells': [{'text': 'v', 'header': False, 'runs': [{'text': 'v', 'style': None}], 'colspan': 1},
                                                    {'text': '', 'header': False, 'runs': [{'text': IMAGE_MARK, 'style': None}], 'colspan': 1}]},
        {'kind': 'term', 'text': 'T', 'runs': [{'text': 'T', 'style': None}]},
        {'kind': 'definition', 'text': 'D\x00', 'runs': [{'text': 'D\x00', 'style': None}]},
        {'kind': 'code', 'text': 'x = 1', 'runs': [{'text': 'x = 1', 'style': None}]},
        {'kind': 'code', 'text': 'y = 2', 'runs': [{'text': 'y = 2', 'style': None}]},
    ]
    groups = epub_works.blocks_of(blocks, images, ['a stamped line'])
    assert [(group.kind, group.numbered, len(group.lines)) for group in groups] == [
        ('paragraph', None, 1), ('list', True, 2), ('list', False, 1), ('table', None, 2), ('terms', None, 2), ('code', None, 2)]
    # an image at its mark, the style of its run kept beside it; the stamped line took its image along, so the row's is the third
    assert [(run.text, run.style, run.image.alt if run.image else None) for run in groups[0].lines[0].runs] == [
        ('x ', None, None), (None, None, 'a'), (' y', 'italic', None)]
    row = groups[3].lines[1].cells
    assert (row[0].runs[0].text, row[1].runs[0].image.alt) == ('v', 'c')
    assert (groups[3].lines[0].cells[0].header, groups[3].lines[0].cells[0].colspan) == (True, 2)
    # NUL never served; no blocks from the core, none served
    assert groups[4].lines[1].runs[0].text == 'D'
    assert epub_works.blocks_of(None, images, []) is None


def test_each_line_names_the_chunks_that_hold_it_a_group_drawn_as_one_every_chunk_of_its_lines():
    images = [epub_works.EpubImage(href='f.png', alt='a figure', inline=False)]
    raw = [{'kind': 'paragraph', 'text': 'One.', 'runs': [{'text': 'One.', 'style': None}]},
           {'kind': 'paragraph', 'text': 'a stamped line', 'runs': [{'text': 'a stamped line', 'style': None}]},
           {'kind': 'list_item', 'text': 'Two', 'runs': [{'text': 'Two', 'style': None}], 'numbered': False},
           {'kind': 'list_item', 'text': 'One.', 'runs': [{'text': 'One.', 'style': None}], 'numbered': False},
           {'kind': 'code', 'text': 'x = 1', 'runs': [{'text': 'x = 1', 'style': None}]},
           {'kind': 'code', 'text': 'y = 2', 'runs': [{'text': 'y = 2', 'style': None}]},
           {'kind': 'paragraph', 'text': IMAGE_MARK, 'runs': [{'text': IMAGE_MARK, 'style': None}]}]
    groups = epub_works.blocks_of(raw, images, ['a stamped line'])
    # the indexed text holds the stamped line the view leaves out; the image's mark stands in it as in the section's text
    text = '\n'.join(block['text'] for block in raw)
    at = text.index
    chunks = [HtmlChunk(id='c1', number=1, text='', start=0, end=at('Two') + 3, overlap=0),
              HtmlChunk(id='c2', number=2, text='', start=at('Two'), end=at('y = 2'), overlap=3),
              HtmlChunk(id='c3', number=3, text='', start=at('y = 2'), end=len(text), overlap=0)]
    shown = epub_works.covered(groups, text, chunks)
    said = [(group.kind, group.chunks, [line.chunks for line in group.lines]) for group in shown]
    # the list's second "One." is the one after "Two", never the first paragraph again; the code block drawn as one holds
    # both chunks of its lines; the figure is held where its mark stands
    assert said == [('paragraph', [1], [[1]]), ('list', [1, 2], [[1, 2], [2]]), ('code', [2, 3], [[2], [3]]), ('image', [3], [[3]])]
    # the cut's groups stay as they were, kept while the file is unchanged
    assert groups[0].chunks is None and groups[0].lines[0].chunks is None
    assert epub_works.covered(None, text, chunks) is None


@pytest.mark.corpus
@pytest.mark.readings
def test_a_served_section_names_for_each_block_the_chunks_that_hold_it(served, monkeypatch):
    path, client = served
    text = load_epub_sections(path, KEY)[0].section.text
    first = text.split('\n')[0]
    chunks = [HtmlChunk(id=f'{KEY}:0000:0', number=1, text=first, start=0, end=len(first), overlap=0),
              HtmlChunk(id=f'{KEY}:0000:1', number=2, text=text[len(first) + 1:], start=len(first) + 1, end=len(text), overlap=0)]
    monkeypatch.setattr(epub_works, 'section_chunks', lambda key, label, database: (chunks, text, 0))
    section = client.get(f'/api/licensed/epub/{KEY}/sections/s1').json()
    # the first line in the first chunk, the figure after the stamped line in the second; the chunks and the text's length
    assert [(group['kind'], group['chunks']) for group in section['blocks']] == [('paragraph', [1]), ('image', [2])]
    assert (len(section['chunks']), section['indexed_characters']) == (2, len(text))


def an_item(text: str, level: int, numbered: bool) -> dict:
    return {'kind': 'list_item', 'text': text, 'runs': [{'text': text, 'style': None}], 'numbered': numbered, 'level': level}


def test_a_deeper_list_item_stands_in_the_list_inside_its_parent_and_never_breaks_the_list_around_it():
    """Loader 4: the core says how deep an item stands; the API serves the nesting, so the view sets nested lists as a
    browser does and numbers nothing itself. A run of unnumbered sub-items stays inside the numbered list around it."""
    raw = [an_item('Research', 1, True), an_item('Where', 2, False), an_item('How', 2, False), an_item('Deeper', 3, True),
           an_item('Data', 1, True), an_item('A bullet', 1, False),
           {'kind': 'paragraph', 'text': 'Between.', 'runs': [{'text': 'Between.', 'style': None}]},
           an_item('An orphan', 2, False), an_item('Its sibling', 2, False)]
    groups = epub_works.blocks_of(raw, [], [])

    def shape(lines):
        return [(line.runs[0].text, line.items_numbered, shape(line.items) if line.items else None) for line in lines]

    assert [(group.kind, group.numbered) for group in groups] == [('list', True), ('list', False), ('paragraph', None), ('list', False)]
    assert shape(groups[0].lines) == [('Research', False, [('Where', None, None), ('How', True, [('Deeper', None, None)])]),
                                      ('Data', None, None)]
    # a numbered list's level-1 items go on past its sub-items; a bulleted level-1 item after it starts its own list
    assert shape(groups[1].lines) == [('A bullet', None, None)]
    # an item deeper than any open one stands where an item of its list would, its siblings beside it
    assert shape(groups[3].lines) == [('An orphan', None, None), ('Its sibling', None, None)]


def test_a_cell_spanning_rows_says_so_and_a_nested_item_is_held_by_its_own_chunks():
    raw = [{'kind': 'row', 'text': 'Grey | 4', 'cells': [
               {'text': 'Grey', 'header': False, 'runs': [{'text': 'Grey', 'style': None}], 'colspan': 1, 'rowspan': 2},
               {'text': '4', 'header': False, 'runs': [{'text': '4', 'style': None}], 'colspan': 2}]},
           an_item('Research', 1, True), an_item('Where', 2, False), an_item('Data', 1, True)]
    groups = epub_works.blocks_of(raw, [], [])
    assert [(cell.colspan, cell.rowspan) for cell in groups[0].lines[0].cells] == [(1, 2), (2, 1)]
    text = 'Grey | 4\nResearch\nWhere\nData'
    chunks = [HtmlChunk(id='c1', number=1, text='', start=0, end=text.index('Where'), overlap=0),
              HtmlChunk(id='c2', number=2, text='', start=text.index('Where'), end=len(text), overlap=0)]
    shown = epub_works.covered(groups, text, chunks)
    research, data = shown[1].lines
    # each line its own chunks, the nested item's in the order walked, the list's group every chunk of its items
    assert (research.chunks, research.items[0].chunks, data.chunks, shown[1].chunks) == ([1], [2], [2], [1, 2])
    assert groups[1].lines[0].items[0].chunks is None  # the cut's own lines stay as they were


def test_a_formula_run_is_served_as_its_bare_latex_and_a_style_the_view_does_not_know_as_plain_text():
    """84.a: the core marks a publisher's formula as a run of style math, its text the delimited LaTeX; the API serves the
    LaTeX bare, with whether it stands displayed. A style the view does not know yet never fails a section (one did, 5 Dec)."""
    runs = epub_works.runs_of([
        {'text': 'the weight ', 'style': None}, {'text': '\\(w_i\\)', 'style': 'math'},
        {'text': ' \\[ \\Sigma w_i = 1 \\] ', 'style': 'math'},
        {'text': '\\(a\\)\\(b\\)', 'style': 'math'},  # two formulas the core joined, standing side by side
        {'text': '\\(a\\) and \\(b\\)', 'style': 'math'},  # words between: not a formula, never typeset
        {'text': 'no delimiters', 'style': 'math'},
        {'text': 'a new kind', 'style': 'formula'}], iter([]))
    assert [(run.text, run.style, run.display) for run in runs] == [
        ('the weight ', None, None), ('w_i', 'math', False), ('\\Sigma w_i = 1', 'math', True), ('a', 'math', False),
        ('b', 'math', False), ('\\(a\\) and \\(b\\)', None, None), ('no delimiters', None, None), ('a new kind', None, None)]


@pytest.mark.corpus
@pytest.mark.readings
def test_a_served_section_counts_its_formulas_and_its_reading_says_what_no_model_has_read(served):
    _, client = served
    section = client.get(f'/api/licensed/epub/{KEY}/sections/s1').json()
    # the invented EPUB keeps no MathML: no formula, and its two images unread
    assert section['formulas'] == 0
    assert section['ladder']['rungs'][-1] == {'level': 'reading and check', 'reached': False, 'said': '2 images not read',
                                              'short': '2 images not read'}


def test_a_run_in_a_link_names_where_it_leads_and_a_note_s_mark_its_note():
    """88.a: the core names a link's target section and block, and a note's mark its note; the API passes both through. A
    note without a link, or a link it cannot follow, is no link: the run stays plain text."""
    runs = epub_works.runs_of([
        {'text': 'Herons wade', 'style': None},
        {'text': '1', 'style': 'sup', 'link': {'label': 's2', 'block': 0}, 'note': '1 Herons are birds.'},
        {'text': 'the next chapter', 'style': None, 'link': {'label': 's3', 'block': 0}},
        {'text': 'odd', 'style': None, 'link': {'label': 's3'}, 'note': 'a note on nothing'},
        {'text': 'loose', 'style': None, 'note': 'no link'}], iter([]))
    said = [(run.text, run.style, run.link.model_dump() if run.link else None, run.note) for run in runs]
    assert said == [('Herons wade', None, None, None), ('1', 'sup', {'label': 's2', 'block': 0}, '1 Herons are birds.'),
                    ('the next chapter', None, {'label': 's3', 'block': 0}, None), ('odd', None, None, None), ('loose', None, None, None)]


def test_each_line_names_its_block_in_the_core_s_order_a_stamped_one_still_counted():
    """88.a: a link names its target block by its place among the section's blocks as the core gives them, so a line keeps
    that place though a stamped line before it is left out, and a nested item keeps its own."""
    raw = [{'kind': 'paragraph', 'text': 'a stamped line', 'runs': [{'text': 'a stamped line', 'style': None}]},
           {'kind': 'paragraph', 'text': 'One.', 'runs': [{'text': 'One.', 'style': None}]},
           an_item('Research', 1, True), an_item('Where', 2, False), an_item('Data', 1, True)]
    groups = epub_works.blocks_of(raw, [], ['a stamped line'])
    assert [line.block for line in epub_works.walked([line for group in groups for line in group.lines])] == [1, 2, 3, 4]


def test_a_formula_read_from_its_image_says_so_on_its_run_and_the_publisher_s_does_not():
    runs = epub_works.runs_of([{'text': '\\(r_t\\)', 'style': 'math', 'read': True}, {'text': '\\[ w_i \\]', 'style': 'math'},
                               {'text': 'plain', 'style': None, 'read': True}], iter([]))
    assert [(run.text, run.display, run.read) for run in runs] == [('r_t', False, True), ('w_i', True, None), ('plain', None, None)]


@pytest.mark.corpus
@pytest.mark.readings
def test_a_section_serves_its_read_formulas_as_read_and_counts_them_apart_from_the_publisher_s(served, monkeypatch, tmp_path):
    """84.a step 2: where a book keeps no MathML, a formula read from its image and confirmed stands in the image's place; the
    invented EPUB's two images are one picture, which an invented store holds as read and confirmed."""
    _, client = served
    store = tmp_path / 'read.json'
    store.write_text(json.dumps({'formulas': {hashlib.sha256(b'\x89PNG').hexdigest(): {'latex': 'r_t', 'how': 'two readers agree'}}}),
                     encoding='utf-8')
    real = epub_works.load_epub_sections
    monkeypatch.setattr(epub_works, 'load_epub_sections', lambda *args, **kwargs: real(*args, **kwargs, read_store=store, formula_cache=None))
    section = client.get(f'/api/licensed/epub/{KEY}/sections/s1').json()
    runs = [run for group in section['blocks'] for line in group['lines'] for run in line['runs'] if run.get('style') == 'math']
    assert [(run['text'], run['display'], run['read']) for run in runs] == [('r_t', False, True), ('r_t', True, True)]
    assert (section['formulas'], section['formulas_read']) == (0, 2)
    assert section['ladder']['rungs'][-1] == {'level': 'reading and check', 'reached': True, 'short': '2 formulas checked',
                                              'said': '2 formulas read from their images, confirmed by a second reader or the judge'}


def test_a_line_that_holds_only_an_image_is_the_image_standing_alone():
    image = epub_works.EpubImage(href='f.png', alt='a figure', inline=False)
    [group] = epub_works.blocks_of([{'kind': 'paragraph', 'text': IMAGE_MARK, 'runs': [{'text': IMAGE_MARK, 'style': None}]}], [image], [])
    assert (group.kind, group.lines[0].image.alt, group.lines[0].runs) == ('image', 'a figure', [])


def test_a_section_s_chunks_come_from_the_private_index_placed_in_its_indexed_text(tmp_path):
    import sqlite3
    database = tmp_path / 'knowledge.sqlite3'
    with sqlite3.connect(database) as connection:
        connection.execute('create table sections (id text primary key, text text)')
        connection.execute('create table chunks (id text primary key, source_id text, section_id text, text text, metadata text)')
        connection.execute('insert into sections values (?, ?)', ('invented:0001', 'Alpha beta gamma. Delta epsilon.'))
        connection.executemany('insert into chunks values (?, ?, ?, ?, ?)', [
            ('invented:0001:0', 'invented', 'invented:0001', 'Alpha beta gamma.', '{"tokens": 4}'),
            ('invented:0001:1', 'invented', 'invented:0001', 'gamma. Delta epsilon.', '{}'),
            ('invented:0001:2', 'invented', 'invented:0001', 'not in the text', '{}'),
            # another work's chunk under the same section name never joins it
            ('other:0001:0', 'other', 'invented:0001', 'Alpha beta gamma.', '{}')])
    connection.close()
    # s2 is the section of ordinal 1: `<work key>:<ordinal>`, as the private index names it
    assert epub_works.index_section_id('invented', 's2') == 'invented:0001'
    chunks, text, not_found = epub_works.section_chunks('invented', 's2', database)
    assert [(chunk.number, chunk.start, chunk.end, chunk.tokens) for chunk in chunks] == [(1, 0, 17, 4), (2, 11, 32, None), (3, None, None, None)]
    assert (text, not_found, chunks[1].overlap) == ('Alpha beta gamma. Delta epsilon.', 1, 6)
    # a section the index does not hold, or an index not built here, gives none
    assert epub_works.section_chunks('invented', 's9', database) is None
    assert epub_works.section_chunks('invented', 's2', tmp_path / 'absent.sqlite3') is None


def test_a_mark_without_an_image_stays_out_rather_than_stand_as_a_broken_one():
    one = epub_works.EpubImage(href='a.png', alt='', inline=True)
    parts = epub_works.parts_of(f'a {IMAGE_MARK} b {IMAGE_MARK} c', [one])
    assert [(part.kind, part.text) for part in parts] == [('text', 'a '), ('image', None), ('text', ' b '), ('text', ' c')]


@pytest.mark.corpus
@pytest.mark.readings
def test_an_image_is_read_from_the_zip_by_a_path_its_sections_name_and_no_other_file(served):
    _, client = served
    answer = client.get(f'/api/licensed/epub/{KEY}/image', params={'href': 'OEBPS/images/eq.png'})
    assert answer.status_code == 200 and answer.content == b'\x89PNG' and answer.headers['content-type'] == 'image/png'
    for href in ('META-INF/container.xml', 'OEBPS/text/ch1.xhtml', 'OEBPS/images/none.png'):
        assert client.get(f'/api/licensed/epub/{KEY}/image', params={'href': href}).status_code == 404, href
    assert client.get('/api/licensed/epub/nothing').status_code == 404
    assert client.get(f'/api/free/epub/{KEY}').status_code == 404  # only the licensed knowledge base has EPUB works


@pytest.mark.corpus
@pytest.mark.readings
def test_the_sources_list_counts_an_epubs_sections_and_never_waits_for_the_cut(served, monkeypatch):
    path, client = served
    monkeypatch.setattr(epub_works, 'warm_in_background', lambda: None)  # the cut below, not in a thread
    def row():
        listed = [work for work in client.get('/api/works').json() if work['knowledge_base'] == 'licensed' and work['epub_key']]
        assert len(listed) == 1
        return listed[0]
    first = row()
    assert (first['title'], first['epub_key'], first['sections'], first['structure_why_not'], first['not_read']) == (
        'An Invented Book', KEY, None, sources.EPUB_COUNTING, None)
    epub_works.warm({KEY: path})
    assert (row()['sections'], row()['structure_why_not']) == (3, None)


def test_public_only_never_reaches_an_epub(monkeypatch):
    # 81.a by construction: the routes answer 404 before anything of an EPUB is read, and the list names none
    def refuse(*_):
        raise AssertionError('a public-only app reached a licensed EPUB')

    for name in ('epubs', 'cut', 'work', 'section', 'image', 'warm'):
        monkeypatch.setattr(epub_works, name, refuse)
    public = TestClient(create_app(public_only=True), base_url=LOCAL)
    for path in (f'/api/licensed/epub/{KEY}', f'/api/licensed/epub/{KEY}/sections/s1', f'/api/licensed/epub/{KEY}/image?href=x.png'):
        assert public.get(path).status_code == 404, path
    assert not any(work['epub_key'] for work in public.get('/api/works').json())


def later(path: Path) -> None:
    """A file's stamp moved on, as a write of it would: its modification time a second later."""
    found = path.stat()
    os.utime(path, ns=(found.st_atime_ns, found.st_mtime_ns + 1_000_000_000))


def cut_through() -> None:
    """Every EPUB cut, the background warm-up a list starts finished, so a count sees no cut still under way."""
    epub_works.warm()
    with epub_works._warming:
        pass


@pytest.mark.corpus
@pytest.mark.readings
def test_a_second_list_parses_no_epub_and_counts_no_readings_again_until_a_file_changes(served, monkeypatch):
    # line 1, 20 Nov: the Sources list cost the same on every call; what does not change between calls is kept, keyed by the
    # stamp (modification time and size) of the file it comes from. Counted, never timed
    path, client = served
    parsed, counted = [], []
    load, summed = epub_works.load_epub_sections, readings.readings_of
    monkeypatch.setattr(epub_works, 'load_epub_sections', lambda *args, **kwargs: parsed.append(args[0]) or load(*args, **kwargs))
    monkeypatch.setattr(readings, 'readings_of', lambda rows: counted.append(len(rows)) or summed(rows))
    client.get('/api/works')
    cut_through()
    first = client.get('/api/works').json()
    parsed.clear()
    counted.clear()
    again = client.get('/api/works').json()
    assert (parsed, counted) == ([], [])
    assert again == first  # the view's numbers exactly as they were
    epub = next(work for work in again if work.get('epub_key') == KEY)
    assert epub['sections'] == 3
    # the export's index written anew: each work's readings counted again; the EPUB rewritten: cut again
    later(readings.licensed_readings().index)
    later(path)
    client.get('/api/works')
    cut_through()
    assert parsed == [path] and counted
    assert client.get('/api/works').json() == first


@pytest.mark.corpus
@pytest.mark.readings
def test_a_request_looks_at_a_files_stamp_once_however_often_it_asks(served, monkeypatch):
    # the Sources list asked the export's index for its stamp twice a work, 4 ms each through the container's mount
    _, client = served
    index = readings.licensed_readings().index
    looked = []
    stat = Path.stat

    def counting(self, *args, **kwargs):
        if self == index:
            looked.append(self)
        return stat(self, *args, **kwargs)

    client.get('/api/works')
    monkeypatch.setattr(Path, 'stat', counting)
    client.get('/api/works')
    assert len(looked) == 1
    # outside a request every call looks again, so nothing kept there can go stale
    stamps.stamp(index)
    stamps.stamp(index)
    assert len(looked) == 3
    with stamps.one_look():
        stamps.stamp(index)
        stamps.stamp(index)
    assert len(looked) == 4


def test_a_shelf_is_read_once_per_state_of_its_file(monkeypatch, tmp_path):
    # every call opened the shelf's store (a git call among it) and read its file again; invented: a shelf of one row
    from backend.search import shelf

    written = tmp_path / 'shelf.json'
    written.write_text(json.dumps({'works': [{'source_id': 'a_work'}]}), encoding='utf-8')
    loads = []
    monkeypatch.setattr(readings, '_SHELVES', {})
    monkeypatch.setattr(unread_pages, 'shelf_path', lambda knowledge_base='licensed': written)
    monkeypatch.setattr(shelf, 'load', lambda knowledge_base: loads.append(knowledge_base) or (
        json.loads(written.read_text('utf-8')) if written.exists() else None))
    assert readings.shelf_of('free') == readings.shelf_of('free') == {'works': [{'source_id': 'a_work'}]}
    assert loads == ['free']
    written.write_text(json.dumps({'works': []}), encoding='utf-8')
    later(written)
    assert readings.shelf_of('free') == {'works': []} and loads == ['free', 'free']
    # gone: asked once more, and its answer kept until the file is there again
    written.unlink()
    assert readings.shelf_of('free') is None and readings.shelf_of('free') is None and loads == ['free', 'free', 'free']
    # another loader, as a test hands in its own shelf: read by it, never answered with the shelf read before
    monkeypatch.setattr(shelf, 'load', lambda knowledge_base: {'works': ['invented']})
    assert readings.shelf_of('free') == {'works': ['invented']}
