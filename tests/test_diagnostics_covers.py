"""The sources list's round of 5 Dec: a work's cover (89.a) found by its file and served only where its knowledge base is,
its extent and its series' said in words (5.a, 6.a), and its edition in the Year cell's short form and the card's (the
operator: one line in every row); and the banner's state while the private index is rebuilt (1.a). Every file, every count
and every state here is invented, but for one check of the free works on this machine."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from test_diagnostics_app import a_licensed_export

from backend.diagnostics import epub_works, readings, sources, work_covers
from backend.diagnostics.app import create_app
from backend.ingestion import index_rebuild
from backend.search import work_summaries

# TestClient's own host, "testserver", is refused like any other name that is not this machine's (app.TRUSTED_HOSTS)
LOCAL = 'http://127.0.0.1'


def test_an_ordinal_edition_is_short_in_the_cell_and_whole_in_the_card_any_other_as_the_catalog_gives_it():
    assert sources.edition_words('3rd') == ('3rd ed.', '3rd edition')
    assert sources.edition_words(' 12th ') == ('12th ed.', '12th edition')
    # never "… onwards edition": a value that is no ordinal stands as it is, the cell cutting it with an ellipsis
    long = 'version of Oct 22, 2026 onwards'
    assert sources.edition_words(long) == (long, long)
    assert sources.edition_words(None) == (None, None) and sources.edition_words('  ') == (None, None)


def test_an_extent_says_pages_or_printed_pages_or_sections_then_words_and_images_where_counted():
    said = [sources.extent_of(found).said for found in (
        {'words': 176900, 'pages': 512, 'pages_printed': False, 'images': 220, 'share': 0.27},
        {'words': 90000, 'pages': 537, 'pages_printed': True, 'sections': 300, 'images': 0, 'share': 0.1},
        {'words': 1, 'sections': 765, 'images': 1, 'share': 0.0},
        {'words': 4000, 'pages': 1, 'images': None, 'share': 0.01})]
    assert said == ['512 pages · 176,900 words · 220 images', '537 printed pages · 90,000 words · 0 images',
                    '765 sections · 1 word · 1 image', '1 page · 4,000 words']
    assert sources.extent_of({'words': 10, 'share': 0.5}).share == 0.5
    assert sources.extent_of(None) is None and sources.extent_of({}) is None


def a_store(tmp_path: Path) -> SimpleNamespace:
    """A store in the shape the cover's file is found in: a read PDF, a catalog entry's PDF and EPUB, invented files."""
    read, unread, missing = tmp_path / 'read.pdf', tmp_path / 'unread.pdf', tmp_path / 'gone.pdf'
    read.write_bytes(b'%PDF'), unread.write_bytes(b'%PDF')
    works = {'a_read_work': {'source_id': 'a_read_work', 'pdf': str(read)}, 'a_gone_work': {'source_id': 'a_gone_work', 'pdf': str(missing)}}
    entries = {'an_unread_work': {'source_id': 'an_unread_work', 'pdf': str(unread)}}
    return SimpleNamespace(
        work=works.get, entry_work=entries.get, pdf_of=lambda found: Path(found['pdf']),
        unread_entries=lambda: [SimpleNamespace(id='an_epub_entry', file='an_invented.epub'), SimpleNamespace(id='a_web_page', file=None)])


def test_a_cover_s_file_is_an_epub_by_its_key_or_its_entry_else_the_pdf_its_export_or_entry_names(tmp_path, monkeypatch):
    epub = tmp_path / 'an_invented.epub'
    monkeypatch.setattr(epub_works, 'epubs', lambda: {'an-invented-key': epub})
    store = a_store(tmp_path)
    found = {work_id: work_covers.file_of(store, 'licensed', work_id)
             for work_id in ('an-invented-key', 'an_epub_entry', 'a_read_work', 'an_unread_work', 'a_gone_work', 'a_web_page')}
    assert found == {'an-invented-key': epub, 'an_epub_entry': epub, 'a_read_work': tmp_path / 'read.pdf',
                     'an_unread_work': tmp_path / 'unread.pdf', 'a_gone_work': None, 'a_web_page': None}
    # a free work is never looked for among the licensed EPUBs
    assert work_covers.file_of(store, 'free', 'an-invented-key') is None


def test_the_cover_route_serves_the_core_s_jpeg_and_none_for_a_work_without_one_or_a_base_not_served(tmp_path, monkeypatch):
    picture = tmp_path / 'a_cover.jpg'
    picture.write_bytes(b'\xff\xd8\xff an invented jpeg')
    monkeypatch.setattr(work_covers, 'cover_of', lambda store, knowledge_base, work_id: picture if work_id == 'with_a_cover' else None)
    client = TestClient(create_app(public_only=True), base_url=LOCAL)
    answer = client.get('/api/free/works/with_a_cover/cover')
    assert (answer.status_code, answer.headers['content-type'], answer.content) == (200, 'image/jpeg', picture.read_bytes())
    # none for this work: no content, and so no error in the browser's console, the view's box framed empty
    assert client.get('/api/free/works/without_one/cover').status_code == 204
    # a licensed cover is a picture of a held work: none from an app started with --public-only
    assert client.get('/api/licensed/works/with_a_cover/cover').status_code == 404


@pytest.mark.corpus
@pytest.mark.readings
def test_the_free_works_carry_their_extent_and_a_cover_where_their_pdf_is_here():
    works = TestClient(create_app(public_only=True), base_url=LOCAL).get('/api/works').json()
    # every free PDF here can be shown by its cover, no web page can
    assert all(work['cover'] for work in works if work['format'] == 'pdf')
    assert all(work['cover'] is None for work in works if work['format'] == 'html')
    # the shelf's extent, its share of the largest at most one, its numbers in words; a series' summed beside it
    extents = [work['extent'] for work in works if work['extent']]
    assert extents and all(0 <= extent['share'] <= 1 and extent['said'] for extent in extents)
    assert any(work['series'] and work['series']['extent'] for work in works)


def test_the_index_rebuild_says_since_when_and_which_works_and_never_under_public_only(monkeypatch, tmp_path):
    """1.a: while a run rebuilds the private index the API says so, for the view's banner; an app started with --public-only
    serves no private index, so it says nothing, whatever the marker holds."""
    marker = {'since': '2026-12-05T16:20:00+00:00', 'works': ['an-invented-work', 'another-invented-work']}
    monkeypatch.setattr(index_rebuild, 'rebuilding', lambda directory: marker)
    assert TestClient(create_app(public_only=True), base_url=LOCAL).get('/api/index-rebuild').json() is None
    monkeypatch.setattr(readings, 'licensed_readings', lambda: a_licensed_export(tmp_path))
    both = TestClient(create_app(), base_url=LOCAL)
    assert both.get('/api/index-rebuild').json() == {**marker, 'works_said': '2 works'}
    # the run ended, or its marker is older than the core's 12 h: none
    monkeypatch.setattr(index_rebuild, 'rebuilding', lambda directory: None)
    assert both.get('/api/index-rebuild').json() is None


def test_a_work_s_one_line_is_served_by_its_shelf_row_s_source_id_and_none_where_it_has_none(monkeypatch):
    """10.a: what a work is and offers, in one line, by the source id its shelf row names, as the core keys the summaries."""
    monkeypatch.setattr(work_summaries, 'load', lambda knowledge_base: {
        'openstax_principles_of_finance_2e': {'summary': 'An invented line on what this work is and what it offers.'}})
    works = {work['id']: work for work in TestClient(create_app(public_only=True), base_url=LOCAL).get('/api/works').json()}
    assert works['openstax_principles_of_finance_2e']['summary'] == 'An invented line on what this work is and what it offers.'
    assert works['openstax_principles_of_accounting_v1']['summary'] is None


@pytest.mark.corpus
@pytest.mark.readings
def test_every_free_work_carries_its_one_line_from_the_tracked_summaries():
    works = TestClient(create_app(public_only=True), base_url=LOCAL).get('/api/works').json()
    assert works and all(work['summary'] and len(work['summary']) < 300 for work in works)


def test_a_pdf_s_free_facts_are_one_line_of_counts_a_zero_left_out():
    """14.a: what a work is chosen by before the local chain reads it whole, in its card under its extent."""
    facts = {'pages': 595, 'turned': 0, 'scans': 595, 'scans_without_text': 595, 'empty_text': 0, 'formula_signs': 41, 'drawn': 0}
    assert sources.facts_said(facts) == '595 scans, 595 without a text layer · 41 with formula signs'
    every = {'pages': 9, 'turned': 2, 'scans': 1, 'scans_without_text': 0, 'empty_text': 3, 'formula_signs': 4, 'drawn': 5}
    assert sources.facts_said(every) == ('1 scan · 3 with an empty text layer · 2 turned · 4 with formula signs · '
                                         '5 with drawn charts or tables')
    # nothing to say, and no facts at all (an EPUB, a web page): none
    assert sources.facts_said({'pages': 10, 'turned': 0, 'scans': 0}) is None and sources.facts_said(None) is None


@pytest.mark.corpus
@pytest.mark.readings
def test_the_free_pdfs_carry_their_facts_and_a_web_page_none():
    works = TestClient(create_app(public_only=True), base_url=LOCAL).get('/api/works').json()
    assert any(work['facts_said'] for work in works if work['format'] == 'pdf')
    assert all(work['facts_said'] is None for work in works if work['format'] == 'html')
