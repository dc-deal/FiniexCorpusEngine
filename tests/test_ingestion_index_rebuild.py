"""1.a: the private index rebuilt in a copy and put in place at once, a marker standing while it is written."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

from backend.ingestion import index_rebuild


def a_database(path, value: str) -> None:
    with closing(sqlite3.connect(path)) as connection, connection:  # closed, not only committed: Windows locks an open file
        connection.execute('create table if not exists t (v text)')
        connection.execute('delete from t')
        connection.execute('insert into t values (?)', (value,))


def read(path) -> str:
    with closing(sqlite3.connect(f'file:{path.as_posix()}?mode=ro', uri=True)) as connection:
        return connection.execute('select v from t').fetchone()[0]


def test_a_reader_sees_the_old_index_whole_until_the_swap_and_the_new_one_after(tmp_path):
    database = tmp_path / 'knowledge.sqlite3'
    a_database(database, 'old')
    copy = index_rebuild.writable_copy(database)
    assert copy.name == 'knowledge.sqlite3.writing' and read(copy) == 'old'
    a_database(copy, 'new')
    assert read(database) == 'old'  # the run's writes are in the copy alone
    index_rebuild.swap(copy, database)
    assert read(database) == 'new' and not copy.exists()


def test_a_swap_a_reader_blocks_falls_back_to_a_copy_into_the_file(tmp_path, monkeypatch):
    database = tmp_path / 'knowledge.sqlite3'
    a_database(database, 'old')
    copy = index_rebuild.writable_copy(database)
    a_database(copy, 'new')

    def held(*_):
        raise PermissionError('a reader holds the file')

    monkeypatch.setattr(index_rebuild.os, 'replace', held)
    index_rebuild.swap(copy, database, attempts=2, pause=0)
    assert read(database) == 'new' and not copy.exists()


def test_the_marker_says_since_when_and_which_works_and_a_stale_one_says_nothing(tmp_path):
    marker = index_rebuild.begin(tmp_path, ['heron-book'])
    found = index_rebuild.rebuilding(tmp_path)
    assert found['works'] == ['heron-book'] and found['since']
    later = datetime.fromisoformat(found['since']) + index_rebuild.STALE_AFTER + timedelta(minutes=1)
    assert index_rebuild.rebuilding(tmp_path, now=later) is None  # a run that died
    index_rebuild.end(marker)
    assert index_rebuild.rebuilding(tmp_path) is None
    (tmp_path / index_rebuild.MARKER).write_text('not json', encoding='utf-8')
    assert index_rebuild.rebuilding(tmp_path) is None
    (tmp_path / index_rebuild.MARKER).write_text(json.dumps({'since': datetime.now(UTC).isoformat()}), encoding='utf-8')
    assert index_rebuild.rebuilding(tmp_path) is not None
