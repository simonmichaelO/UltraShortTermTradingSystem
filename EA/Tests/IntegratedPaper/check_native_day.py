"""Exact supplied-clock day source and compiling semantic mutation evidence, not MT5."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import build_kernel as build
MUTATIONS=[
 ('mid-day baseline invented','s.day_known=false; s.requested_mode=0;\n  }\nvoid UstsDayLog','s.day_known=true; s.requested_mode=0;\n  }\nvoid UstsDayLog'),
 ('boundary continuity omitted','server_msc%86400000==0 && contiguous','server_msc%86400000==0'),
 ('wrong midnight accepted','server_msc%86400000==0 && contiguous','server_msc%86400000==250 && contiguous'),
 ('stale mark omitted','s.feeds[i].last_msc!=s.now_msc || s.bid[i]<100 || s.ask[i]<s.bid[i]','s.bid[i]<100 || s.ask[i]<s.bid[i]'),
 ('pending reserve ignored','s.pending_id!=0','false'),
 ('unknown operation ignored','x.operations[i].state!=1','x.operations[i].state<0'),
 ('mapping change ignored','mapping_version!=1','mapping_version<0'),
 ('cash booked as profit','b.policy_hold=true; UstsDayInvalidate(s,b,9);','s.cash_cents+=cents; b.policy_hold=true; UstsDayInvalidate(s,b,9);'),
 ('cash duplicate doubled','if(b.cash[i].nonce==nonce)','if(b.cash[i].nonce==nonce && false)'),
 ('restart forgets peak','b.last_observed_msc=-1; b.last_server_msc=-1;','s.peak_cents=s.equity_cents; b.last_observed_msc=-1; b.last_server_msc=-1;'),
 ('new day auto arms','s.requested_mode=0; UstsS2ClearActive(s.instruments);','s.requested_mode=1; UstsS2ClearActive(s.instruments);'),
]
def main():
 base=build.source();host=(build.HERE/'paper_host.cpp').read_text().split('int main()',1)[0];tests=(build.HERE/'day_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-day-') as directory:
  directory=Path(directory);output=build.native.run_cpp(base+host+tests,'g++',directory,'native day');print(output)
  if output!='NATIVE_DAY 77 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if base.count(old)!=1:raise AssertionError(label+' anchor '+str(base.count(old)))
   try:build.native.run_cpp(base.replace(old,new,1)+host+tests,'g++',directory,label)
   except subprocess.CalledProcessError as e:
    if e.returncode!=1 or e.stderr or 'FAILED ' not in e.stdout:raise
   else:raise AssertionError(label+' survived')
 print(f'NATIVE_DAY mutations {len(MUTATIONS)}/{len(MUTATIONS)} detected; supplied-fiction evidence only')
if __name__=='__main__':main()
