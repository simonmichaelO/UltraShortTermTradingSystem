"""Exact execution-source portable assertions and compiling semantic mutations. Not MetaEditor/broker evidence."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import build_kernel as build

MUTATIONS = [
 ('reserve released early','s.reserved_risk+=(distance+5)*o.remaining','s.reserved_risk+=0*(distance+5)*o.remaining'),
 ('cancel releases requested risk','w.orders[n].cancel_op=op; w.orders[n].cancel_reason=reason;', 'w.orders[n].remaining=0; w.orders[n].cancel_op=op; w.orders[n].cancel_reason=reason;'),
 ('fill fee omitted','s.cash_cents-=2*units;', 's.cash_cents-=0*units;'),
 ('fill dedup disabled','if(w.fills[j].nonce==nonce)','if(w.fills[j].nonce==nonce && false)'),
 ('fill context omitted','o.instrument!=instrument || o.context!=context','o.instrument!=instrument'),
 ('unknown auto filled','if(o.uncertain || o.state==8) continue;', 'if(false && (o.uncertain || o.state==8)) continue;'),
 ('amend prematurely effective','w.orders[n].amend_op=op; w.orders[n].venue_trigger=price;', 'w.orders[n].amend_op=op; w.orders[n].venue_trigger=price; w.orders[n].trigger=price;'),
 ('lost cancel releases reserve','w.operations[p].state=2; UstsExecReserve(s,w);', 'w.operations[p].state=2; w.orders[i].remaining=0; UstsExecReserve(s,w);'),
 ('slot budget omitted','UstsPaperPositionCount(s)+UstsExecReservedSlots(w)+2>5','UstsPaperPositionCount(s)+UstsExecReservedSlots(w)>5'),
 ('third child accepted','(o.fill_events==1 && units!=o.remaining)','false'),
 ('slippage fault omitted','o.side*(price-o.trigger)>UstsExecSlipCap(instrument)','false'),
 ('duplicate retry accepted','o.state!=6 || o.retry_used || o.retry_count!=0','o.state!=6 || o.retry_count!=0'),
]

def main():
 base=build.source();host=(build.HERE/'paper_host.cpp').read_text().split('int main()',1)[0];tests=(build.HERE/'execution_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-execution-') as directory:
  directory=Path(directory)
  output=build.native.run_cpp(base+host+tests,'g++',directory,'native execution');print(output)
  if output!='NATIVE_EXECUTION 137 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if base.count(old)!=1:raise AssertionError(label+' anchor')
   try:build.native.run_cpp(base.replace(old,new,1)+host+tests,'g++',directory,label)
   except subprocess.CalledProcessError as error:
    if error.returncode!=1 or error.stderr or 'FAILED ' not in error.stdout:raise
   else:raise AssertionError(label+' survived')
 print(f'NATIVE_EXECUTION mutations {len(MUTATIONS)}/{len(MUTATIONS)} detected; portable supplied-fiction evidence only')

if __name__=='__main__':main()
