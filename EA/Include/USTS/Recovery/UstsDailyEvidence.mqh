#ifndef USTS_S2_DAILY_EVIDENCE_MQH
#define USTS_S2_DAILY_EVIDENCE_MQH
#include <USTS\Recovery\UstsRecoveryAuthority.mqh>
#include <USTS\Risk\UstsDailySafety.mqh>
// Supplied evidence contract only. No production provider or broker/day identity proof.
void UstsS2InitDailyObservation(UstsS2DailyObservation &o)
  {
   o.scope=""; o.config=0; o.day=0; o.observed_msc=0; o.equity_cents=0;
   o.complete=false; o.continuity=false; o.cash_complete=false; o.cash_changed=false; o.flat=false;
  }
void UstsS2RefuseDailyReport(UstsS2DailyReport &r)
  {
   r.accepted=false; r.entry_blocked=true; r.emergency_required=true;
   r.manage_existing=true; r.monitoring_only=false;
  }
bool UstsS2SameDailyObservation(const UstsS2DailyObservation &a,const UstsS2DailyObservation &b)
  {
   return(a.scope==b.scope && a.config==b.config && a.day==b.day
      && a.observed_msc==b.observed_msc && a.equity_cents==b.equity_cents
      && a.complete==b.complete && a.continuity==b.continuity
      && a.cash_complete==b.cash_complete && a.cash_changed==b.cash_changed && a.flat==b.flat);
  }
class UstsS2DailyEvidenceSource
  {
public:
   virtual bool Observe(const UstsS2RecoveryRoot &root,UstsS2DailyObservation &o)
     { UstsS2InitDailyObservation(o); return(false); }
  };
#endif
