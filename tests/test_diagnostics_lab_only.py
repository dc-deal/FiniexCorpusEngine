"""A page whose every reading is a Lab reading (line 1's export contract of 6 Dec, the operator: "is there no reading layer I can
check?"): the export lists it with `lab_only`, no reading of its own and its Lab readings as attempts. The view takes it as a
page of its text layer with Lab readings, never as a read page: not counted as read, its page saying so, its Lab section
holding the readings, a Lab reading recalled on it as on any page. A row that lacks a reading without saying `lab_only` is
refused as before. The export is invented over the free Kelly pages, so no licensed text stands here."""

import copy
import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_diagnostics_app import KELLY, LOCAL, a_licensed_export

from backend.diagnostics import readings
from backend.diagnostics.app import create_app

NULLED = ('reading_key', 'model', 'form', 'class_now', 'image_sha256', 'image_size', 'resolution', 'class_when_collected',
          'cost_usd', 'text_file')


def with_a_lab_page(tmp_path, lab_only: bool = True) -> tuple[readings.Readings, list[dict]]:
    """The invented licensed export, its p. 5 read in the Lab alone: Kelly p. 4's Lab readings, no reading of its own."""
    a_licensed_export(tmp_path)
    row = copy.deepcopy(readings.Readings().row(KELLY, 4))
    lab = [attempt for attempt in row['attempts'] if attempt.get('prototype') or attempt.get('test_reading')]
    for attempt in lab:
        attempt['work'] = 'a-licensed-book'
    row.update({field: None for field in NULLED})
    row.update(knowledge_base='licensed', source_id='a_licensed_book', work='a-licensed-book', pdf_page=5, attempts=lab, check=None,
               route='text layer', route_level='fallback', fallback='text layer', text_sha256=None, chosen=None, attempt=None,
               **({'lab_only': True} if lab_only else {}))
    index = json.loads((tmp_path / 'index.json').read_text(encoding='utf-8'))
    index['pages'].append(row)
    (tmp_path / 'index.json').write_text(json.dumps(index), encoding='utf-8')
    return readings.Readings(tmp_path), lab


@pytest.mark.corpus
@pytest.mark.readings
def test_a_lab_only_page_is_a_text_layer_page_with_lab_readings_never_a_read_one(monkeypatch, tmp_path):
    store, lab = with_a_lab_page(tmp_path)
    assert lab, 'Kelly p. 4 holds a Lab reading to borrow'
    monkeypatch.setattr(readings, 'licensed_readings', lambda: store)
    client = TestClient(create_app(), base_url=LOCAL)
    # the work counts its three read pages, as without it
    licensed = next(work for work in client.get('/api/works').json() if work['id'] == 'a_licensed_book')
    assert licensed['readings']['pages'] == 3
    # in the work's pages: not read, its text layer serving it, its Lab readings said beside it
    pages = {page['pdf_page']: page for page in client.get('/api/licensed/works/a_licensed_book/pages').json()['pages']}
    said = f"{len(lab)} Lab reading{'' if len(lab) == 1 else 's'}"
    assert (pages[5]['read'], pages[5]['listed_state'], pages[5]['lab_said']) == (False, 'not_read', said)
    assert all(page['lab_said'] is None for number, page in pages.items() if number != 5)


@pytest.mark.corpus
@pytest.mark.readings
def test_its_page_says_it_has_no_reading_of_its_own_and_its_lab_holds_the_readings(monkeypatch, tmp_path):
    store, lab = with_a_lab_page(tmp_path)
    monkeypatch.setattr(readings, 'licensed_readings', lambda: store)
    client = TestClient(create_app(), base_url=LOCAL)
    page = client.get('/api/licensed/works/a_licensed_book/pages/5').json()
    assert (page['read'], page['trace'], page['reading']) == (False, None, None)
    assert page['said'].startswith('No reading of its own · ')
    assert (page['form']['readings_count'], page['form']['lab_count'], len(page['attempts'])) == (0, len(lab), len(lab))
    # a Lab reading recalled on it, as on any page; its text is the reading store's, which this invented base has not
    key = lab[0]['reading_key']
    recalled = client.get('/api/licensed/works/a_licensed_book/pages/5/recall', params={'judgement': key})
    assert recalled.status_code == 200 and recalled.json()['reading_key'] == key


@pytest.mark.corpus
@pytest.mark.readings
def test_a_row_without_a_reading_that_does_not_say_lab_only_is_still_refused(tmp_path):
    store, _ = with_a_lab_page(tmp_path, lab_only=False)
    with pytest.raises(ValidationError):
        store.pages('licensed', 'a_licensed_book', 'a_licensed_book')
