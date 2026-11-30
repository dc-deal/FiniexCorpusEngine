"""Reading groups (52.a) and the registry of models and parameters (53.a), first part: groups are append-only and a reading in
none is the root's; a parameter set must be registered before a reading names it, and an older reading gets its set by its
cell, marked derived."""

import sqlite3

import pytest

from backend.conversion.reading import parameter_sets
from backend.conversion.store import pipeline_db


def test_a_group_is_made_once_filled_without_doubles_and_never_changed(tmp_path):
    db = tmp_path / 'pipeline.sqlite'
    pipeline_db.create_group('free', 'night-2026-11-26', 'Night of 26 Nov', 'four local readers', 'line 1', path=db)
    with pytest.raises(ValueError):
        pipeline_db.create_group('free', 'night-2026-11-26', 'again', 'again', 'line 1', path=db)
    with pytest.raises(ValueError):
        pipeline_db.create_group('free', 'Not A Slug', 'x', 'y', 'line 1', path=db)
    assert pipeline_db.add_to_group('free', 'night-2026-11-26', ['a', 'b', 'a'], path=db) == 2
    assert pipeline_db.add_to_group('free', 'night-2026-11-26', ['b', 'c'], path=db) == 1
    assert pipeline_db.reading_groups('free', path=db)[0]['readings'] == 3
    assert pipeline_db.groups_of_readings('free', path=db) == {'a': ['night-2026-11-26'], 'b': ['night-2026-11-26'],
                                                               'c': ['night-2026-11-26']}
    with pytest.raises(ValueError):
        pipeline_db.add_to_group('free', 'no-such-group', ['a'], path=db)
    with pipeline_db.connect('free', db) as connection, pytest.raises(sqlite3.DatabaseError):
        connection.execute("UPDATE reading_groups SET name = 'x'")
    with pipeline_db.connect('free', db) as connection, pytest.raises(sqlite3.DatabaseError):
        connection.execute('DELETE FROM reading_group_members')


def test_a_group_made_without_its_document_finds_it_by_its_place(tmp_path):
    from backend.conversion.store import reading_export
    (tmp_path / 'heldout-2026-11-28.md').write_text('# a group document\n', encoding='utf-8')
    groups = [{'group_id': 'heldout-2026-11-28', 'document': None}, {'group_id': 'no-document-yet', 'document': None},
              {'group_id': 'night-2026-11-26', 'document': 'docs/experiments/night-2026-11-26.md'}]
    found = reading_export.groups_with_documents('free', groups, tmp_path)
    assert found[0] == {'group_id': 'heldout-2026-11-28', 'document': 'docs/experiments/heldout-2026-11-28.md',
                        'document_by': 'its place'}
    assert found[1] == groups[1] and found[2] == groups[2]  # none written yet; one named when it was made
    assert reading_export.groups_with_documents('licensed', groups, tmp_path)[0]['document'] is None  # stays local


def test_a_test_cell_holds_every_reading_its_import_produced_even_one_stored_under_another_label(tmp_path):
    # review 56.a, F1: V9's answers equalled V6's on 17 pages, stored once under V6's label; V9 held 3 of its 20 pages
    db = tmp_path / 'pipeline.sqlite'
    assert pipeline_db.record_cell_readings('free', 'LAB-PADDLE-V6-MP', ['k1', 'k2'], 'run', path=db) == 2
    assert pipeline_db.record_cell_readings('free', 'LAB-PADDLE-V9-MP', ['k1', 'k2', 'k3', 'k1'], 'run', path=db) == 3
    assert pipeline_db.record_cell_readings('free', 'LAB-PADDLE-V9-MP', ['k1'], 'run', path=db) == 0  # recorded once
    assert pipeline_db.cells_of_readings('free', path=db) == {'k1': ['LAB-PADDLE-V6-MP', 'LAB-PADDLE-V9-MP'],
                                                              'k2': ['LAB-PADDLE-V6-MP', 'LAB-PADDLE-V9-MP'],
                                                              'k3': ['LAB-PADDLE-V9-MP']}
    with pipeline_db.connect('free', db) as connection, pytest.raises(sqlite3.DatabaseError):
        connection.execute('DELETE FROM test_cell_readings')


def test_a_store_of_no_knowledge_base_reads_no_pipeline_database(tmp_path):
    from backend.conversion.reading import vision_batches
    from backend.conversion.store.reading_store import Store
    store = Store(tmp_path / 'vision')
    assert store.mirror is None
    assert vision_batches.readings_of(['LAB-PADDLE-V9-MP'], store) == []


def test_no_group_is_an_empty_root(tmp_path):
    assert pipeline_db.reading_groups('free', path=tmp_path / 'none.sqlite') == []
    assert pipeline_db.groups_of_readings('free', path=tmp_path / 'none.sqlite') == {}


def test_an_unregistered_parameter_set_is_refused_and_a_registered_one_is_named_with_its_hash():
    with pytest.raises(ValueError):
        parameter_sets.require('no-such-set/1')
    named = parameter_sets.require('paddleocr-vl-pipeline/1')
    assert named['version'] == 'paddleocr-vl-pipeline/1' and len(named['sha256']) == 64


def test_every_set_names_a_registered_model_and_host_and_a_known_state():
    for version, entry in parameter_sets.sets().items():
        parameter_sets.require(version)
        assert entry['state'] in parameter_sets.STATES, version


def test_an_older_reading_gets_its_set_by_its_cell_marked_derived_and_a_named_one_wins():
    derived = parameter_sets.of_record({'cell': 'LAB-PADDLE-MP'})
    assert derived['version'] == 'paddleocr-vl-page/1' and derived['derived'] == 'by its cell'
    named = {'version': 'paddleocr-vl-pipeline/1', 'sha256': 'a' * 64}
    assert parameter_sets.of_record({'cell': 'LAB-PADDLE-MP', 'parameter_set': named}) == named
    assert parameter_sets.of_record({'cell': 'MP-SM'}) is None  # the pipeline's sets follow in the issue's second part


def test_a_retired_set_says_its_known_limits():
    assert parameter_sets.sets()['paddleocr-vl-page/1']['limits']
