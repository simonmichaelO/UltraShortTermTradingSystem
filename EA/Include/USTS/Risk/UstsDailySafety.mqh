#ifndef USTS_S2_DAILY_SAFETY_MQH
#define USTS_S2_DAILY_SAFETY_MQH
// Pure supplied-fact policy. No clock, I/O, reset, bootstrap or entry authority.
#define USTS_S2_DAILY_LONG_MAX 9223372036854775807
struct UstsS2DailyState
  {
   bool known;
   string scope;
   long config;
   long day;
   long start_cents;
   long peak_cents;
   long last_msc;
   bool target;
   bool drawdown;
   bool hold;
  };
struct UstsS2DailyObservation
  {
   string scope;
   long config;
   long day;
   long observed_msc;
   long equity_cents;
   bool complete;
   bool continuity;
   bool cash_complete;
   bool cash_changed;
   bool flat;
  };
struct UstsS2DailyReport
  {
   bool accepted;
   bool entry_blocked;
   bool emergency_required;
   bool manage_existing;
   bool monitoring_only;
  };
void UstsS2InitDailyState(UstsS2DailyState &s)
  {
   s.known=false; s.scope=""; s.config=0; s.day=0; s.start_cents=0;
   s.peak_cents=0; s.last_msc=0; s.target=false; s.drawdown=false; s.hold=true;
  }
bool UstsS2DailyStateValid(const UstsS2DailyState &s)
  {
   return(s.known && s.scope!="" && s.config>0 && s.day>0 && s.start_cents>0
      && s.peak_cents>=s.start_cents && s.last_msc>0);
  }
void UstsS2EvaluateDaily(UstsS2DailyState &s,const UstsS2DailyObservation &o,UstsS2DailyReport &r)
  {
   r.accepted=false; r.entry_blocked=true; r.emergency_required=s.drawdown;
   r.manage_existing=true; r.monitoring_only=false;
   if(!UstsS2DailyStateValid(s) || s.hold || !o.complete || !o.continuity
      || !o.cash_complete || o.cash_changed || o.scope!=s.scope || o.config!=s.config
      || o.day!=s.day || o.observed_msc<=s.last_msc || o.equity_cents<=0)
     {
      s.hold=true;
      r.emergency_required=true;
      return;
     }
   if(o.equity_cents>s.peak_cents) s.peak_cents=o.equity_cents;
   // floor(3*peak/5), without overflowing 3*peak; integer equity <= this
   // is precisely at/beyond a 40% decline, even at fractional-cent thresholds.
   long threshold=(s.peak_cents/5)*3+((s.peak_cents%5)*3)/5;
   if(o.equity_cents<=threshold) s.drawdown=true;
   // When start*16 is unrepresentable no representable equity reaches target.
   if(s.start_cents<=USTS_S2_DAILY_LONG_MAX/16 && o.equity_cents>=s.start_cents*16) s.target=true;
   s.last_msc=o.observed_msc;
   r.accepted=true;
   r.emergency_required=s.drawdown;
   r.monitoring_only=s.target && o.flat && !s.drawdown;
  }
#endif
