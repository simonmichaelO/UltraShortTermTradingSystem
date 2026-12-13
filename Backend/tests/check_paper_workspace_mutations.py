"""Compile and execute deliberate semantic mutations in isolated module copies."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'Backend/app/paper_workspace.py'
MUTATIONS = [
 ('cold restart mode', "experiment.actions.append(Action(kind='restart'))", "experiment.actions.append(Action(kind='mode', value=1))", 'test_restart_retains_facts_and_revokes_paper'),
 ('stale revision', "if current['workspace']['revision'] != request.expected_revision:", 'if False:', 'test_lost_reply_same_key_never_duplicates_exposure'),
 ('key reuse payload', "entry['request'] != request.model_dump()", 'False', 'test_lost_reply_same_key_never_duplicates_exposure'),
 ('head digest', "if prior != head[1] or user_commands", 'if False or user_commands', 'test_cold_bad_head_is_not_recovered_or_rewritten'),
 ('writer exclusion', 'fcntl.flock(self.lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)', 'pass', 'test_writer_exclusion'),
 ('command capacity', "if current['workspace']['user_commands'] + len(request.actions) > MAX_USER_COMMANDS:", 'if False:', 'test_command_capacity_does_not_evict_and_recovery_has_own_budget'),
 ('old authorising receipt', "current['receipt'] = dict(request_id=request.request_id, revision=entry['revision'], duplicate=True)", "current['state'] = entry['result']['state']; current['receipt'] = dict(request_id=request.request_id, revision=entry['revision'], duplicate=True)", 'test_restart_retains_facts_and_revokes_paper'),
 ('transaction rollback', '                        db.rollback()', '                        db.commit()', 'test_sql_failure_rolls_back_and_no_acknowledgement'),
]


def main():
    original = SOURCE.read_text()
    storage = (ROOT / 'Backend/app/paper_storage.py').read_text()
    with TemporaryDirectory(prefix='tickframe-workspace-mutations-') as directory:
        directory = Path(directory)
        app = directory / 'app'
        app.mkdir()
        (app / '__init__.py').write_text('')
        shutil.copyfile(ROOT / 'Backend/app/paper_system.py', app / 'paper_system.py')
        for label, old, new, case in MUTATIONS:
            source = storage if label == 'writer exclusion' else original
            if source.count(old) != 1:
                raise AssertionError(label + ' mutation anchor is ambiguous')
            (app / 'paper_storage.py').write_text(storage)
            (app / 'paper_workspace.py').write_text(original)
            mutated = source.replace(old, new, 1)
            compile(mutated, str(app / 'paper_workspace.py'), 'exec')
            (app / ('paper_storage.py' if label == 'writer exclusion' else 'paper_workspace.py')).write_text(mutated)
            env = dict(os.environ, PYTHONPATH=str(directory), PYTHONDONTWRITEBYTECODE='1')
            run = subprocess.run([sys.executable, '-B', '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
                                  str(ROOT / 'Backend/tests/test_paper_workspace.py') + '::' + case],
                                 cwd=ROOT, env=env, capture_output=True, text=True, timeout=40)
            if run.returncode != 1 or 'FAILED ' not in run.stdout or 'ERROR ' in run.stdout:
                raise AssertionError(label + ' survived or did not execute cleanly:\n' + run.stdout + run.stderr)
            print('WORKSPACE mutation detected:', label, flush=True)
    print(f'WORKSPACE mutations {len(MUTATIONS)}/{len(MUTATIONS)} detected; supplied-fiction host evidence only')


if __name__ == '__main__':
    main()
