int checked=0,failed=0;
void expect(const char *label,bool ok){checked++;if(!ok){failed++;std::cout<<"FAILED "<<label<<"\n";}}
UstsS2DailyState seed(){UstsS2DailyState s;UstsS2InitDailyState(s);s.known=true;s.scope="fixture";s.config=4;s.day=7;s.start_cents=100;s.peak_cents=150;s.last_msc=1000;s.hold=false;return s;}
UstsS2DailyObservation observation(){UstsS2DailyObservation o;o.scope="fixture";o.config=4;o.day=7;o.observed_msc=1001;o.equity_cents=100;o.complete=true;o.continuity=true;o.cash_complete=true;o.cash_changed=false;o.flat=false;return o;}
int main(){
 UstsS2DailyState s;UstsS2DailyReport r;auto o=observation();UstsS2InitDailyState(s);
 UstsS2EvaluateDaily(s,o,r);expect("no mid-day bootstrap",!r.accepted&&s.hold&&r.entry_blocked&&r.emergency_required&&s.peak_cents==0);
 for(int variant=0;variant<19;variant++){
  s=seed();o=observation();
  switch(variant){case 0:s.known=false;break;case 1:s.scope="";break;case 2:s.config=0;break;case 3:s.day=0;break;case 4:s.start_cents=0;break;case 5:s.peak_cents=99;break;case 6:s.last_msc=0;break;case 7:s.hold=true;break;case 8:o.complete=false;break;case 9:o.continuity=false;break;case 10:o.cash_complete=false;break;case 11:o.cash_changed=true;break;case 12:o.scope="other";break;case 13:o.config++;break;case 14:o.day++;break;case 15:o.day--;break;case 16:o.observed_msc=1000;break;case 17:o.observed_msc=999;break;case 18:o.equity_cents=0;break;}
  auto before=s;UstsS2EvaluateDaily(s,o,r);
  expect("invalid observation retains state and holds",!r.accepted&&r.entry_blocked&&r.emergency_required&&r.manage_existing&&!r.monitoring_only&&s.hold&&s.peak_cents==before.peak_cents&&s.last_msc==before.last_msc&&s.day==before.day&&s.target==before.target&&s.drawdown==before.drawdown);
  o=observation();o.observed_msc=2000;UstsS2EvaluateDaily(s,o,r);expect("hold never auto clears",!r.accepted&&s.hold);
 }
 for(long peak=100;peak<=299;peak++){
  long limit=(peak/5)*3+((peak%5)*3)/5;
  for(int delta=0;delta<=1;delta++){
   s=seed();s.peak_cents=peak;o=observation();o.equity_cents=limit+delta;
   UstsS2EvaluateDaily(s,o,r);
   expect("exact fractional-cent drawdown boundary",r.accepted&&r.entry_blocked&&s.drawdown==(delta==0)&&r.emergency_required==(delta==0)&&s.peak_cents==peak&&s.last_msc==1001);
  }
 }
 s=seed();o=observation();o.equity_cents=200;UstsS2EvaluateDaily(s,o,r);expect("floating-inclusive new peak",r.accepted&&s.peak_cents==200&&!s.drawdown);
 o.observed_msc++;o.equity_cents=120;UstsS2EvaluateDaily(s,o,r);expect("drawdown uses updated peak",s.drawdown&&r.emergency_required);
 o.observed_msc++;o.equity_cents=300;UstsS2EvaluateDaily(s,o,r);expect("recovery cannot clear drawdown",s.drawdown&&r.emergency_required&&s.peak_cents==300);
 for(int delta=-1;delta<=0;delta++)for(int flat=0;flat<=1;flat++){
  s=seed();o=observation();o.equity_cents=1600+delta;o.flat=flat!=0;UstsS2EvaluateDaily(s,o,r);
  expect("16x inclusive target",r.accepted&&s.target==(delta==0)&&r.monitoring_only==(delta==0&&flat==1)&&r.manage_existing&&r.entry_blocked);
 }
 s=seed();s.target=true;o=observation();o.flat=true;UstsS2EvaluateDaily(s,o,r);expect("target persists below threshold",s.target&&r.monitoring_only);
 s=seed();s.target=true;s.drawdown=true;o=observation();o.flat=true;UstsS2EvaluateDaily(s,o,r);expect("emergency wins over monitoring",s.target&&s.drawdown&&r.emergency_required&&!r.monitoring_only);
 s=seed();s.target=true;s.drawdown=true;o=observation();o.cash_changed=true;UstsS2EvaluateDaily(s,o,r);expect("cash hold preserves both latches",s.target&&s.drawdown&&s.hold&&!r.accepted);
 s=seed();s.start_cents=USTS_S2_DAILY_LONG_MAX/16;s.peak_cents=s.start_cents;o=observation();o.equity_cents=s.start_cents*16;UstsS2EvaluateDaily(s,o,r);expect("maximum representable target",s.target&&r.accepted);
 s=seed();s.start_cents=USTS_S2_DAILY_LONG_MAX/16+1;s.peak_cents=s.start_cents;o=observation();o.equity_cents=USTS_S2_DAILY_LONG_MAX;UstsS2EvaluateDaily(s,o,r);expect("unrepresentable target never wraps",!s.target&&r.accepted&&s.peak_cents==USTS_S2_DAILY_LONG_MAX);
 s=seed();s.peak_cents=USTS_S2_DAILY_LONG_MAX;o=observation();o.equity_cents=(s.peak_cents/5)*3+((s.peak_cents%5)*3)/5;UstsS2EvaluateDaily(s,o,r);expect("max peak arithmetic",s.drawdown&&r.accepted);
 std::cout<<"DAILY_SAFETY "<<checked<<" checked; "<<failed<<" failed\n";return failed?1:0;
}
