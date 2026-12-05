"""10.a: one line per work, what it is and what it offers; derived from what is served, kept with its model, never asked
twice for the same input, never for a held work. Every work here is invented."""

from backend.search import work_summaries
from backend.search.page_index import Page


def test_the_input_is_the_title_the_headings_in_order_and_the_opening_text():
    pages = [Page('heron', 's1', 1, 'The Way of the Heron', 'p', section='Cover'),
             Page('heron', 's2', 1, 'Herons wade. ' * 40, 'p', section='Book > Chapter 1 > Wading'),
             Page('heron', 's3', 1, 'They stand. ' * 40, 'p', section='Book > Chapter 1 > Wading'),
             Page('heron', 's4', 1, 'They wait. ' * 40, 'p', section='Book > Chapter 2 > Waiting')]
    text = work_summaries.input_of('The Way of the Heron', pages)
    assert text.startswith('Title: The Way of the Heron')
    assert 'Cover\nWading\nWaiting' in text  # each heading once, in order
    assert 'Herons wade.' in text and text.index('Herons wade.') < text.index('They stand.')
    assert 'Opening text:\nThe Way' not in text  # a title page is not the opening


def test_a_line_is_cleaned_and_cut_at_a_word():
    assert work_summaries.clean('  "a guide to wading birds."  ') == 'a guide to wading birds'
    long = 'a practitioner\'s guide ' + 'to herons and their patient ways ' * 12  # past MAX_CHARACTERS, a bound only
    cut = work_summaries.clean(long)
    assert len(cut) <= work_summaries.MAX_CHARACTERS and cut.endswith('…') and not cut[:-1].endswith(' ')


def test_a_work_held_back_or_unchanged_or_written_by_a_person_is_not_asked(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from backend.search import search_server, shelf

    pages = [Page(key, 's1', 1, f'{key} text. ' * 60, 'p', section='Chapter') for key in ('a', 'b', 'c', 'd')]
    works = {key: SimpleNamespace(title=f'Work {key}') for key in ('a', 'b', 'c', 'd')}
    monkeypatch.setattr(search_server, 'knowledge_bases', lambda public_only=False: {'free': (pages, works)})
    rows = [{'work': 'a', 'source_id': 'work_a', 'held': None}, {'work': 'b', 'source_id': 'work_b', 'held': 'held back'},
            {'work': 'c', 'source_id': 'work_c', 'held': None}, {'work': 'd', 'source_id': 'work_d', 'held': None}]
    monkeypatch.setattr(shelf, 'load', lambda base: {'works': rows})
    unchanged = work_summaries.input_of('Work c', [pages[2]])
    import hashlib

    kept = {'work_c': {'summary': 'x', 'input_sha256': hashlib.sha256(unchanged.encode('utf-8')).hexdigest()},
            'work_d': {'summary': 'y', 'by': 'the session', 'input_sha256': 'old'}}
    monkeypatch.setattr(work_summaries, 'load', lambda base: kept)
    todo = work_summaries.plan()
    assert [item['work'] for item in todo] == ['work_a']  # b held, c unchanged, d a line written by hand
    assert work_summaries.estimate_usd(todo) > 0
