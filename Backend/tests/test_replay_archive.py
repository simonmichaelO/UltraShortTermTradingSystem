from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3

import pytest

from app.database.sample_store import seed_store
from app.replay import store
from app.replay.engine import replay
from app.replay.model import ReplayInput
from app.replay.store import ArchiveFull, ArchiveUnavailable, ReplayArchive


def test_missing_archive_reads_and_lookup_do_not_create_directory(tmp_path):
    path = tmp_path / 'new folder' / 'runs.sqlite3'
    archive = ReplayArchive(path)
    assert archive.list_runs() == (False, ())
    assert archive.get_run('a' * 64) is None
    assert not path.parent.exists()


def test_saved_results_reopen_read_only_and_have_distinct_fictional_and_save_times(tmp_path):
    path = tmp_path / 'spaces # $' / 'runs.sqlite3'
    archive = ReplayArchive(path)
    first_result = replay(ReplayInput())
    second_result = replay(ReplayInput(scenario='feed_gap'))
    first_new, first = archive.save(first_result)
    second_new, second = archive.save(second_result)
    assert first_new and second_new and first.run_id != second.run_id
    assert first.saved_at_utc != first_result.synthetic_start_utc
    original = path.read_bytes()
    reopened = ReplayArchive(path)
    assert reopened.list_runs() == (True, (second, first))
    assert reopened.get_run(first.run_id).result == first_result
    assert reopened.get_run(second.run_id).result == second_result
    assert reopened.save(first_result) == (False, first)
    assert path.read_bytes() == original
    assert not list(path.parent.glob('runs.sqlite3-*'))


def test_sample_store_is_not_adopted_or_updated(tmp_path):
    path = tmp_path / 'old-sample.sqlite3'
    seed_store(path)
    original = path.read_bytes()
    archive = ReplayArchive(path)
    for call in (archive.list_runs, lambda: archive.save(replay(ReplayInput()))):
        with pytest.raises(ArchiveUnavailable):
            call()
    assert path.read_bytes() == original


@pytest.mark.parametrize('fault', ['partial_payload', 'unknown_version', 'extra_table', 'bad_stamp'])
def test_damaged_or_unknown_replay_archive_is_not_overwritten(tmp_path, fault):
    path = tmp_path / 'runs.sqlite3'
    archive = ReplayArchive(path)
    r = replay(ReplayInput())
    archive.save(r)
    with closing(sqlite3.connect(path)) as db, db:
        if fault == 'partial_payload':
            db.execute("UPDATE replay_runs SET payload_json = '{}' ")
        elif fault == 'unknown_version':
            db.execute('PRAGMA user_version = 99')
        elif fault == 'extra_table':
            db.execute('CREATE TABLE unwanted(name TEXT)')
        else:
            db.execute("UPDATE replay_runs SET saved_at_utc = 'x' || substr(saved_at_utc, 2)")
    original = path.read_bytes()
    with pytest.raises(ArchiveUnavailable):
        archive.list_runs()
    with pytest.raises(ArchiveUnavailable):
        archive.save(r)
    assert path.read_bytes() == original


def test_path_and_symlink_are_not_files_to_overwrite(tmp_path):
    real_path = tmp_path / 'actual.sqlite3'
    real_path.write_bytes(b'not a replay archive')
    link = tmp_path / 'pointer.sqlite3'
    try:
        link.symlink_to(real_path)
    except OSError:
        pytest.skip('OS permissions do not allow a test symlink')
    with pytest.raises(ArchiveUnavailable):
        ReplayArchive(link).save(replay(ReplayInput()))
    assert link.is_symlink() and real_path.read_bytes() == b'not a replay archive'


def test_full_archive_preserves_duplicates_and_never_evicts(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'MAX_RUNS', 1)
    path = tmp_path / 'runs.sqlite3'
    archive = ReplayArchive(path)
    result = replay(ReplayInput())
    created, info = archive.save(result)
    assert created
    original = path.read_bytes()
    with pytest.raises(ArchiveFull):
        archive.save(replay(ReplayInput(seed=1)))
    assert archive.save(result) == (False, info)
    assert archive.list_runs() == (True, (info,)) and path.read_bytes() == original


def test_simultaneous_duplicate_saves_report_only_one_creation(tmp_path):
    archive = ReplayArchive(tmp_path / 'isolated.sqlite3')
    result = replay(ReplayInput())
    with ThreadPoolExecutor(max_workers=6) as pool:
        replies = tuple(pool.map(archive.save, [result] * 12))
    assert sum(created for created, _ in replies) == 1
    assert len({(row.run_id, row.saved_at_utc) for _, row in replies}) == 1
    assert archive.list_runs() == (True, (replies[0][1],))


def test_first_write_failure_rolls_back_only_new_file(tmp_path, monkeypatch):
    path = tmp_path / 'runs.sqlite3'
    archive = ReplayArchive(path)

    def fail(*args):
        raise sqlite3.OperationalError('disposable fault')

    monkeypatch.setattr(store, '_read_snapshot', fail)
    with pytest.raises(ArchiveUnavailable):
        archive.save(replay(ReplayInput()))
    assert not path.exists() and not list(path.parent.glob('runs.sqlite3-*'))
