"""The Lab's groups, models and parameter sets in the view (the operator's 52.a and 53.a): a reading's cell, parameter set
and groups on its row, a text another reading's verdict holds for, a group's page and the registry, from invented readings
and the tracked registry and group documents alone, so no licensed text or title stands in a tracked file; and the routes
over the free export where this machine holds it."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.diagnostics import lab_groups, page_form
from backend.diagnostics.app import create_app

LOCAL = 'http://127.0.0.1'


# a judgement and a reading as the page's parsed export gives them, read by their fields alone, as in the form's own tests
def a_judgement(**fields):
    given = {'version': 'judge/1', 'version_state': 'active', 'model': 'an-invented-judge', 'mode': 'batch', 'again': 0,
             'stored_at': '2026-11-05T08:29:30+00:00', 'verdict': 'ok', 'outcome': 'ok', 'judge_outcome': None, 'findings': [],
             'reader_rules': None, 'cost_usd': 0.0075, 'counts': True, 'recall': 'k1:judge/1:0', 'judgement_key': 'j1',
             'standing': True, 'agent_prompt': None}
    return SimpleNamespace(**{**given, **fields})


def an_attempt(key, **fields):
    given = {'reading_key': key, 'number': 1, 'purpose': 'first reading', 'cell': 'AN-INVENTED-CELL', 'reader_version': 'page/1',
             'prototype': None, 'test_reading': None, 'promoted': None, 'agent_prompt': None, 'retry_of': None,
             'retry_of_number': None, 'model': 'an-invented-reader', 'mode': 'batch', 'attempt': 0, 'class_now': 'ok',
             'stored_at': '2026-11-02T14:46:20+00:00', 'deviation': None, 'cost_usd': 0.016, 'format_errors': [], 'check': None,
             'judgements': [], 'shown': False}
    return SimpleNamespace(**{**given, **fields})
FINANCE = 'openstax_principles_of_finance_2e'
SET = {'version': 'an-invented-set/2', 'state': 'prototype', 'model': 'an-invented-model', 'host': 'an-invented-host',
       'runtime': 'an invented server, every layer on the GPU', 'parameters': {'max_tokens': 4096},
       'stages': [{'stage': 'layout', 'model': 'an-invented-layout', 'what': 'regions'}, {'stage': 'assemble', 'model': None, 'what': 'code'}],
       'limits': ['the formulas chosen by a judge'], 'used_by_cells': ['LAB-INVENTED-V2'], 'run': 'an_invented_run', 'decision': '61.a'}


def a_lab_attempt(key, **fields):
    given = {'prototype': True, 'test_reading': True, 'cell': 'LAB-INVENTED-V2', 'groups': ['an-invented-group'],
             'parameter_set': SimpleNamespace(version='an-invented-set/2', sha256='ab' * 32, derived=None), 'same_text_as': None}
    return an_attempt(key, **{**given, **fields})


def test_a_lab_reading_names_its_cell_its_parameter_set_and_its_groups_and_a_shared_text_the_verdict_it_takes():
    judged = a_lab_attempt('k2', number=2, judgements=[a_judgement(recall='k2:judge/1:0', counts=False, standing=False)])
    judged.cells = ['LAB-INVENTED-V2', 'LAB-INVENTED-V4']
    shared = a_lab_attempt('k3', number=3, stored_at='2026-11-28T09:00:00+00:00',
                           parameter_set=SimpleNamespace(version='an-invented-set/3', sha256=None, derived='by its cell'),
                           same_text_as=SimpleNamespace(reading_key='k2', cell='LAB-INVENTED-V2'))
    served = an_attempt('k1', shown=True, judgements=[a_judgement()])
    context = {'sets': {'an-invented-set/2': SET}, 'groups': {'an-invented-group': 'An invented group'}}
    form = page_form.form_of([served, judged, shared], [], None, context)
    rows = {row.key: row for row in form.lab}
    # 52.a, 53.a: its cell, its parameter set, its groups by name
    assert (rows['k2'].cell, rows['k2'].cells, rows['k2'].parameter_set) == (
        'LAB-INVENTED-V2', ['LAB-INVENTED-V2', 'LAB-INVENTED-V4'], 'an-invented-set/2')
    assert rows['k3'].cells is None
    assert [(group.group_id, group.name) for group in rows['k2'].groups] == [('an-invented-group', 'An invented group')]
    # the set's runtime, stages and limits in its card, the registry's words
    card = [(row.label, row.value) for row in rows['k2'].parameter_set_hover]
    assert card == [('version', 'an-invented-set/2'), ('state', 'prototype'), ('model', 'an-invented-model'), ('host', 'an-invented-host'),
                    ('runtime', 'an invented server, every layer on the GPU'), ('stage: layout', 'an-invented-layout · regions'),
                    ('stage: assemble', 'code · code'), ('limit', 'the formulas chosen by a judge')]
    # a set the registry does not hold here says so; one the core named by the cell says so
    assert [(row.label, row.value) for row in rows['k3'].parameter_set_hover] == [
        ('version', 'an-invented-set/3'), ('registry', 'not in the registry on this machine'), ('named', 'by its cell')]
    # a text never judged whose bytes another reading's verdict holds for: said as that reading's, never as its own
    assert (rows['k3'].result_state, rows['k3'].result_said, rows['k3'].reason_said, rows['k3'].same_text_as) == (
        'none', 'same text', 'judged as an-invented-set/2: ok', 'an-invented-set/2')
    # a pipeline reading in no group has no line for one
    assert (form.readings[0].groups, form.readings[0].parameter_set) == (None, None)


def a_store(rows, groups):
    return SimpleNamespace(rows=lambda: rows, _index=lambda: {'groups': groups, 'pages': rows})


GROUP = {'group_id': 'an-invented-group', 'knowledge_base': 'free', 'name': 'An invented group', 'description': 'an invented run',
         'document': 'docs/experiments/heldout-b-2026-11-29.md', 'created_by': 'line 1', 'created_at': '2026-11-29T13:13:35+00:00',
         'readings': 3}


def a_row(work, page, attempts):
    return {'source_id': work, 'pdf_page': page, 'attempts': attempts}


def a_member(key, cell, **fields):
    return {'reading_key': key, 'cell': cell, 'groups': ['an-invented-group'], 'parameter_set': {'version': f'{cell.lower()}/1'},
            'class_now': 'ok', 'judgements': [], **fields}


def test_a_group_s_page_holds_its_words_its_document_and_its_readings_by_cell():
    # a shared text names a reading of its own page, whose text it is byte for byte
    rows = [a_row('a_free_work', 4, [a_member('k1', 'LAB-B', judgements=[{'verdict': 'bad', 'outcome': 'ok'}], cells=['LAB-B', 'LAB-C']),
                                     a_member('k3', 'LAB-B', same_text_as={'reading_key': 'k1', 'cell': 'LAB-B'}),
                                     {'reading_key': 'k0', 'cell': 'FREE-SM', 'groups': None}]),
            a_row('a_free_work', 2, [a_member('k2', 'LAB-A', class_now='malformed')])]
    page = lab_groups.group_page(a_store(rows, [GROUP]), 'free', 'an-invented-group', lambda base, work: f'the title of {work}')
    assert (page.name, page.readings, page.created_by, page.document) == ('An invented group', 3, 'line 1', GROUP['document'])
    # its document, the core's Markdown as HTML with HTML off: the tracked file's heading and its table
    assert page.document_html.startswith('<h1>Held-out set B') and '<table>' in page.document_html and page.document_why_not is None
    # its readings by cell, each with its page, its result in the row's words, a shared text said as the other's
    # a reading two cells produced alike stands under each (F1)
    assert [(cell.cell, cell.count) for cell in page.cells] == [('LAB-A', 1), ('LAB-B', 2), ('LAB-C', 1)]
    assert page.cells[2].members[0].reading_key == 'k1'
    assert [(one.pdf_page, one.reading_key, one.result_said, one.same_text_as) for one in page.cells[1].members] == [
        (4, 'k1', 'ok', None), (4, 'k3', 'same text', 'lab-b/1')]
    assert page.cells[0].members[0].result_said == 'malformed' and page.cells[0].members[0].title == 'the title of a_free_work'
    # a group the export does not name has no page
    assert lab_groups.group_page(a_store(rows, [GROUP]), 'free', 'another', lambda base, work: work) is None


@pytest.mark.parametrize('path, why', [
    (None, 'the group names no document'),
    ('README.md', 'README.md is not a document under docs/'),
    ('docs/../README.md', 'docs/../README.md is not a document under docs/'),
    ('docs/experiments/not-there.md', 'docs/experiments/not-there.md is not on this machine'),
])
def test_a_group_s_document_is_read_only_from_a_markdown_file_under_docs(path, why):
    assert lab_groups.render_document(path) == (None, why)


def test_markdown_in_a_document_never_reaches_the_page_as_html():
    html = lab_groups.MarkdownIt('commonmark', {'html': False}).render('<script>alert(1)</script>\n\n**bold**')
    assert '<script>' not in html and '&lt;script&gt;' in html and '<strong>bold</strong>' in html


def test_the_models_view_holds_the_registry_and_links_each_set_to_its_cells_groups():
    # the reading stored under V13's label, which V14 produced alike: a set V14 used finds the group through it (F1)
    rows = [a_row('a_free_work', 4, [a_member('k1', 'LAB-PADDLE-V13-MP', cells=['LAB-PADDLE-V13-MP', 'LAB-PADDLE-V14-MP'])])]
    view = lab_groups.models_view({'free': a_store(rows, [{**GROUP, 'name': 'An invented group'}])})
    registry = lab_groups.parameter_sets.registry()
    assert [one.version for one in view.parameter_sets] == [entry['version'] for entry in registry['parameter_sets']]
    assert len(view.hosts) == len(registry['hosts']) and len(view.models) == len(registry['models'])
    # a set used by a cell whose readings belong to a group links to it; the others link to none
    linked = [(one.version, [group.group_id for group in one.groups]) for one in view.parameter_sets if one.groups]
    assert linked == [(entry['version'], ['an-invented-group']) for entry in registry['parameter_sets']
                      if {'LAB-PADDLE-V13-MP', 'LAB-PADDLE-V14-MP'} & set(entry['used_by_cells'])]
    # a host's and a model's fields as rows of a label and a value, the id and the kind or vendor apart
    host = view.hosts[0]
    assert host.id == registry['hosts'][0]['id'] and all(row.label not in ('id', 'kind') for row in host.rows)
    # a set's parameters flattened to words
    assert lab_groups.said({'as': 'set/1', 'changed': {'thinking': 'on', 'max_tokens': 4096}}) == 'as set/1, changed thinking on, max tokens 4096'


@pytest.mark.readings
def test_finance_p446_tells_its_lab_readings_apart_and_the_group_and_models_routes_answer():
    client = TestClient(create_app(public_only=True), base_url=LOCAL)
    form = client.get(f'/api/free/works/{FINANCE}/pages/446').json()['form']
    sets = [row['parameter_set'] for row in form['lab'] if row['parameter_set']]
    # every Lab reading by its own parameter set: two of one model and one cell are told apart (the operator's finding)
    assert len(sets) == len(set(sets)) and len(sets) >= 2
    # V9's reading is stored under V8's label; the row names V9 among its cells (F1)
    assert any('LAB-PADDLE-V9-MP' in (row['cells'] or []) for row in form['lab'])
    shared = [row for row in form['lab'] if row['same_text_as']]
    assert shared and all(row['result_said'] == 'same text' and row['reason_said'].startswith('judged as ') for row in shared)
    group = client.get('/api/free/groups/heldout-b-2026-11-29').json()
    assert group['readings'] == sum(cell['count'] for cell in group['cells']) and group['document_html'].startswith('<h1>')
    assert len(client.get('/api/models').json()['parameter_sets']) == len(lab_groups.parameter_sets.registry()['parameter_sets'])
    assert client.get('/api/free/groups/not-a-group').status_code == 404
    assert client.get('/api/licensed/groups/heldout-b-2026-11-29').status_code == 404
