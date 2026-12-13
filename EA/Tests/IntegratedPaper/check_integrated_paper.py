"""Integrated source tests. No MetaEditor, terminal, broker or native execution."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import build_kernel as build
MUTATIONS=[
 ('target scale','s.day_start_cents * 16','s.day_start_cents * 2'),
 ('daily drawdown','s.peak_cents * 60','s.peak_cents * 50'),
 ('individual ceiling','individual * 100 > equity * 10','individual * 100 > equity * 11'),
 ('aggregate ceiling','aggregate * 100 > equity * 40','aggregate * 100 > equity * 41'),
 ('margin ceiling','margin * 100 > equity * 70','margin * 100 > equity * 71'),
 ('unknown reservation','s.reserved_risk = risk;','s.reserved_risk = 0;'),
 ('restart mode','s.context++; s.requested_mode = 0;','s.context++; s.requested_mode = 1;'),
 ('manage when Off','UstsPaperManage(s, instrument);','if(s.requested_mode == 1) UstsPaperManage(s, instrument);'),
]
def main():
 base=build.source();host=(build.HERE/'paper_host.cpp').read_text().split('int main()',1)[0];tests=(build.HERE/'native_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-paper-') as directory:
  directory=Path(directory)
  output=build.native.run_cpp(base+host+tests,'g++',directory,'integrated paper');print(output)
  if output!='INTEGRATED_PAPER 64 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if base.count(old)!=1:raise AssertionError(label+' anchor')
   try:build.native.run_cpp(base.replace(old,new,1)+host+tests,'g++',directory,label)
   except subprocess.CalledProcessError as error:
    if error.returncode!=1 or error.stderr or 'FAILED ' not in error.stdout:raise
   else:raise AssertionError(label+' survived')
 print(f'INTEGRATED_PAPER mutations {len(MUTATIONS)}/{len(MUTATIONS)}; not MetaEditor')
if __name__=='__main__':main()
