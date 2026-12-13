"""Executable/compiling local persistence mutations. No terminal or broker access."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parents[2]
MUTATIONS=[
 ('retained missing-store witness','paper_storage.py','if witnessed:', 'if False and witnessed:', 'test_missing_database_beside_witness_refused_after_restart[archive]'),
 ('database inode/descriptor pin','paper_storage.py',"if (self.identity(self.path) != self.file_identity\n                    or self.fd_identity(self.database_fd) != self.file_identity):",'if False:', 'test_identical_replacement_is_not_accepted[archive]'),
 ('writer witness identity','paper_storage.py',"if (self.identity(self.lock_path) != self.lock_identity\n                    or self.fd_identity(self.lock.fileno()) != self.lock_identity):",'if False:', 'test_writer_witness_disappearance_or_replacement[replace-archive]'),
 ('sticky file fault','paper_storage.py','if self.fault:', 'if False and self.fault:', 'test_unlinked_database_not_recreated_and_restore_does_not_clear_live_fault[archive]'),
 ('workspace running registry floor','paper_workspace.py','if self.heads is not None and before != self.heads:', 'if False and self.heads is not None:', 'test_same_inode_cold_snapshot_rollback_detected_in_running_service[workspace]'),
 ('archive running inventory floor','paper_system.py','if self.inventory is not None and before != self.inventory:', 'if False and self.inventory is not None:', 'test_same_inode_cold_snapshot_rollback_detected_in_running_service[archive]'),
 ('exact schema objects','paper_storage.py',"if set(objects) != {('table', name) for name in tables}:", 'if False:', 'test_schema_and_registry_change_fail_closed_without_repair[trigger-archive]'),
 ('workspace uncertain-commit latch','paper_workspace.py','if committing:', 'if False and committing:', 'test_uncertain_commit_freezes_until_explicit_service_recovery[before_commit-workspace]'),
 ('archive uncertain-commit latch','paper_storage.py','if committing:', 'if False and committing:', 'test_uncertain_commit_freezes_until_explicit_service_recovery[before_commit-archive]'),
 ('runtime no-create SQLite open','paper_storage.py',"'?mode=rw'", "'?mode=rwc'", 'test_runtime_rw_open_itself_cannot_create_file'),
]
def main():
 with TemporaryDirectory(prefix='tickframe-storage-mutations-') as folder:
  root=Path(folder);app=root/'app';app.mkdir();(app/'__init__.py').write_text('')
  for label,module,old,new,case in MUTATIONS:
   for name in ('paper_system.py','paper_workspace.py','paper_storage.py'):
    shutil.copyfile(ROOT/'Backend/app'/name,app/name)
   source=(app/module).read_text()
   if source.count(old)!=1:raise AssertionError(label+' anchor ambiguous')
   changed=source.replace(old,new,1);compile(changed,str(app/module),'exec');(app/module).write_text(changed)
   env=dict(os.environ,PYTHONPATH=str(root),PYTHONDONTWRITEBYTECODE='1')
   run=subprocess.run([sys.executable,'-B','-m','pytest','-q','-p','no:cacheprovider',str(ROOT/'Backend/tests/test_paper_storage.py')+'::'+case],cwd=ROOT,env=env,capture_output=True,text=True,timeout=40)
   if run.returncode!=1 or 'FAILED ' not in run.stdout or 'ERROR ' in run.stdout:raise AssertionError(label+' survived or did not execute cleanly:\n'+run.stdout+run.stderr)
   print('STORAGE mutation detected:',label,flush=True)
 print(f'STORAGE mutations {len(MUTATIONS)}/{len(MUTATIONS)} detected; local supplied-fiction evidence only')
if __name__=='__main__':main()
