int checks=0,failed=0;
void expect(const string& name,bool ok){checks++;if(!ok){failed++;Print("FAILED ",name);}}
UstsDecisionBar bar(long end,long open,long close,long width=2){UstsDecisionBar b;b.end_msc=end;b.open=open;b.close=close;b.high=std::max(open,close)+width;b.low=std::min(open,close)-width;b.ticks=240;return b;}
void analyse(UstsDecisionBook &b,long bid,long ask,long delta=1){b.last_quote[0]=decision_origin+250;b.insight[0].tick_delta=delta;UstsDecisionAnalyse(b,0,decision_origin+250,bid,ask);}
int main(){
 UstsDecisionBook b;UstsDecisionInit(b);
 for(int k=0;k<40;k++)expect("all frames start unqualified",b.counts[k]==0&&!UstsDecisionFrameReady(b,k,decision_origin));
 expect("invalid frame safe",!UstsDecisionFrameReady(b,-1,decision_origin)&&!UstsDecisionFrameReady(b,40,decision_origin));
 seed_decision_fixture(b,0);
 for(int i=0;i<10;i++)for(int f=0;f<4;f++){
  int k=i*4+f;expect("real minute aggregates exact complete counts",b.counts[k]==(f==3?24:32));
  expect("frame close excludes future forming data",b.bars[k*32+b.counts[k]-1].end_msc==decision_origin);
 }
 auto future=bar(decision_origin+60000,10000,10001);expect("future bar refused",!UstsDecisionSupplyMinute(b,0,future,decision_origin)&&b.last_minute_end[0]==decision_origin);
 expect("duplicate bar refused",!UstsDecisionSupplyMinute(b,0,bar(decision_origin,10000,10001),decision_origin));
 auto malformed=bar(decision_origin+60000,10000,10001);malformed.high=9999;expect("inverted OHLC refused",!UstsDecisionSupplyMinute(b,0,malformed,decision_origin+60000));
 malformed=bar(decision_origin+60001,10000,10001);expect("misaligned minute refused",!UstsDecisionSupplyMinute(b,0,malformed,decision_origin+60001));
 malformed=bar(decision_origin+60000,10000,10001);malformed.ticks=0;expect("empty coverage refused",!UstsDecisionSupplyMinute(b,0,malformed,decision_origin+60000));
 UstsDecisionInit(b);UstsDecisionSupplyMinute(b,0,bar(120000,10000,10001),180000);UstsDecisionSupplyMinute(b,0,bar(180000,10001,10002),180000);
 expect("partial left M3 is not a completed bar",b.counts[0]==2&&b.counts[1]==0);
 seed_decision_fixture(b,0);UstsDecisionSupplyMinute(b,0,bar(decision_origin+120000,10000,10001),decision_origin+120000);
 expect("minute gap invalidates all old frame readiness",b.counts[0]==1&&b.counts[1]==0&&b.counts[2]==0&&b.counts[3]==0);
 seed_decision_fixture(b,0);long high=b.bars[2*32+31].high;
 UstsDecisionPushQuote(b,0,decision_origin+250,10500,10502);UstsDecisionAnalyse(b,0,decision_origin+250,10500,10502);
 expect("forming spike cannot rewrite structure",b.insight[0].structure_high==high && b.counts[0]==32);
 expect("stale required frames block",!UstsDecisionFrameReady(b,2,decision_origin+300000));
 long last=b.last_quote[0];UstsDecisionPushQuote(b,0,last-1,10510,10512);expect("quote rollback ignored",b.last_quote[0]==last);
 UstsDecisionPushQuote(b,0,last+2000,10510,10512);expect("quote gap clears frames and fictitious pressure",b.counts[2]==0&&b.insight[0].tick_delta==0);
 seed_decision_fixture(b,0);analyse(b,10050,10052,1);expect("aligned trend breakout candidate",b.insight[0].gate==0&&b.insight[0].strategy==1&&b.insight[0].direction==1);
 expect("spread fee stress disclosed, no probability",b.insight[0].roundtrip_cost_unit==7 && b.insight[0].target_gross_unit>7);
 expect("structural protective stop executable side",b.insight[0].stop_price<b.insight[0].structure_low);
 analyse(b,10050,10052,-1);expect("tick direction veto",b.insight[0].gate==23);
 b.counts[3]=0;analyse(b,10050,10052,1);expect("H1 optional not fabricated",b.insight[0].gate==0&&!b.insight[0].h1_known);
 seed_decision_fixture(b,0);for(int j=0;j<32;j++)if(j<b.counts[3])b.bars[3*32+j].close=12000-j*10;
 analyse(b,10050,10052,1);expect("known contrary H1 veto",b.insight[0].gate==25&&b.insight[0].h1_bias==-1);
 seed_decision_fixture(b,0);int n=b.counts[1];b.bars[32+n-1].close=b.bars[32+n-2].close-1;
 analyse(b,10050,10052,1);expect("M3 setup disagreement veto",b.insight[0].gate==22);
 seed_decision_fixture(b,0);n=b.counts[0];b.bars[n-1].close=b.bars[n-2].close-1;
 analyse(b,10050,10052,1);expect("M1 refinement disagreement veto",b.insight[0].gate==22);
 seed_decision_fixture(b,0);analyse(b,9980,9982,1);expect("pullback distinct from breakout",b.insight[0].strategy==2&&b.insight[0].gate==0);
 seed_decision_fixture(b,1);analyse(b,9980,9982,1);expect("range reversion distinct strategy",b.insight[0].strategy==3&&b.insight[0].regime==2&&b.insight[0].stop_price<9980);
 seed_decision_fixture(b,0);analyse(b,10050,10150,1);expect("cost dominated quiet regime refused",b.insight[0].regime==3&&b.insight[0].gate==21);
 seed_decision_fixture(b,0);analyse(b,11000,11002,1000);expect("abnormal expansion refused",b.insight[0].regime==4&&b.insight[0].gate==21);
 UstsPaperSystem s;UstsPaperInit(s,100000);seed_decision_fixture(b,0);std::vector<std::pair<long,long>> curve;
 UstsPaperCommand(s,2,0);UstsPaperCommand(s,1,1);step(s,0,7,3,curve,&b);
 expect("native core warmup cannot be overridden",s.accepted==0&&s.last_gate==10);
 step(s,0,7,5,curve,&b);expect("completed ten-second micro context required",s.accepted==0&&s.last_gate==26);
 step(s,0,7,12,curve,&b);expect("integrated research engine opens bounded Paper positions",s.accepted>0&&UstsPaperPositionCount(s)<=5);
 expect("micro context derived from completed five and ten seconds",b.insight[0].micro_ready&&b.insight[0].micro5_momentum>0&&b.insight[0].micro10_momentum>0);
 expect("native strategy attribution present",b.strategy_for_id[s.positions[0].id]==1);
 UstsPaperSystem micro=s;UstsDecisionBook microbook=b;microbook.insight[0].gate=0;microbook.insight[0].direction=1;micro.feeds[0].windows[1].completed.close_bid=micro.feeds[0].windows[1].completed.open_bid-1;UstsDecisionMicro(micro,microbook,0);expect("opposing completed micro momentum veto",microbook.insight[0].gate==27);
 long accepted=s.accepted,stop=s.positions[0].stop;UstsPaperCommand(s,1,0);UstsPaperCommand(s,2,1);UstsPaperCommand(s,5,0);UstsPaperCommand(s,6,0);step(s,0,7,10,curve,&b);
 expect("decision faults mode and selection do not suspend management",s.accepted==accepted && (!s.positions[0].open||s.positions[0].stop>stop));
 int strategy=b.strategy_for_id[1];UstsPaperCommand(s,3,0);UstsDecisionRestart(b);
 expect("restart revokes frames without erasing attribution",b.counts[0]==0&&b.counts[2]==0&&b.strategy_for_id[1]==strategy&&s.requested_mode==0);
 UstsPaperCommand(s,2,0);UstsPaperCommand(s,1,1);step(s,0,7,10,curve,&b);
 expect("restart retains fault priority over signal",s.accepted==accepted&&s.last_gate==7);
 UstsPaperInit(s,100000);seed_decision_fixture(b,0);UstsPaperCommand(s,2,0);UstsPaperCommand(s,1,1);step(s,0,7,20,curve,&b);accepted=s.accepted;
 UstsPaperCommand(s,3,0);UstsDecisionRestart(b);UstsPaperCommand(s,2,0);UstsPaperCommand(s,1,1);step(s,0,7,10,curve,&b);
 expect("restart cannot silently reseed history",s.accepted==accepted&&b.insight[0].gate==20);
 UstsPaperInit(s,100000);seed_decision_fixture(b,0);UstsPaperCommand(s,2,0);UstsPaperCommand(s,1,1);UstsPaperCommand(s,7,0);step(s,0,7,20,curve,&b);
 expect("uncertain outcomes stay unfilled under new engine",s.pending_id>0&&UstsPaperPositionCount(s)==0&&s.intents.count==1&&s.reserved_risk>0);
 UstsPaperInit(s,100000);seed_decision_fixture(b,0);UstsPaperCommand(s,2,0);UstsPaperCommand(s,1,1);step(s,2,7,60,curve,&b);
 expect("shock stop management precedes feature eligibility",s.drawdown_latched&&s.trade_count>0&&UstsPaperPositionCount(s)==0);
 seed_decision_fixture(b,0);b.counts[2]=0;analyse(b,10050,10052,1);expect("M5 structure mandatory even when M1 M3 H1 ready",b.insight[0].gate==20);
 seed_decision_fixture(b,0);analyse(b,10050,10052,1);UstsDecisionAnalyse(b,0,0,10050,10052);expect("invalid analysis clears stale candidate",b.insight[0].gate==20&&b.insight[0].direction==0);
 UstsDecisionInit(b);for(long t=20000;t<=60000;t+=250)UstsDecisionPushQuote(b,0,t,10000,10002);
 expect("runtime partial left minute never promoted",b.counts[0]==0);
 for(long t=60250;t<=120000;t+=250)UstsDecisionPushQuote(b,0,t,10000,10002);
 expect("following fully observed runtime minute accepted",b.counts[0]==1);
 UstsDecisionInit(b);for(int minute=1;minute<=1440;minute++){long c=10000+1440-minute;UstsDecisionSupplyMinute(b,0,bar(minute*60000L,c+1,c),decision_origin);}
 analyse(b,9950,9952,-1);expect("short strategy has correctly sided structural stop",b.insight[0].gate==0&&b.insight[0].direction==-1&&b.insight[0].stop_price>9952);
 seed_decision_fixture(b,0);b.counts[2]=6;analyse(b,10050,10052,1);expect("six true ranges require seven M5 closes",b.insight[0].gate==20);
 seed_decision_fixture(b,0);analyse(b,10050,10052,1);long atr=b.insight[0].atr;b.bars[2*32+b.counts[2]-7].close-=1000;analyse(b,10050,10052,1);expect("first true range includes preceding close outside six-bar lookback",b.insight[0].atr>atr+150);
 Print("NATIVE_DECISIONS ",checks," checked; ",failed," failed");return failed?1:0;
}
