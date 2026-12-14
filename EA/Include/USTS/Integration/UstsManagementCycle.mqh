#ifndef USTS_S2_MANAGEMENT_CYCLE_MQH
#define USTS_S2_MANAGEMENT_CYCLE_MQH
#include <USTS\Recovery\UstsRecoveryOwner.mqh>
// Report-only delivery. No sender or assertion of actual position protection.
class UstsS2ManagementReportSink
  {
public:
   virtual bool Deliver(const UstsS2AccountSafetyReport &report) { return(false); }
  };
struct UstsS2ManagementCycleReport
  {
   bool entered;
   bool entry_blocked;
   bool assessment_required;
   bool management_delivered;
   bool daily_attempted;
   bool audit_attempted;
   int daily_result;
   int audit_result;
   long audit_ack;
   UstsS2AccountSafetyReport safety;
   UstsS2DailyReport daily;
  };
void UstsS2InitManagementCycleReport(UstsS2ManagementCycleReport &r)
  {
   r.entered=false; r.entry_blocked=true; r.assessment_required=true;
   r.management_delivered=false; r.daily_attempted=false; r.audit_attempted=false;
   r.daily_result=USTS_S2_OWNER_BLOCKED; r.audit_result=USTS_S2_OWNER_BLOCKED; r.audit_ack=0;
   UstsS2InitAccountSafetyReport(r.safety); UstsS2RefuseDailyReport(r.daily);
  }
class UstsS2ManagementCycle
  {
private:
   bool m_running;
public:
   UstsS2ManagementCycle(void) { m_running=false; }
   void Run(UstsS2RecoveryOwner &owner,UstsS2AccountSafetySource &safety,UstsS2ManagementReportSink &sink,
            UstsS2RecoveryAuthority &authority,UstsS2DailyEvidenceSource &daily,const string scope,
            const string environment,const long config,const long now,const long age,
            UstsS2ManagementCycleReport &report)
     {
      UstsS2InitManagementCycleReport(report);
      if(m_running) return;
      m_running=true; report.entered=true;
      owner.ReviewAccountSafetyOnly(safety,scope,environment,config,now,age,report.safety);
      report.management_delivered=sink.Deliver(report.safety);
      UstsS2LifecycleSnapshot retained;
      if(owner.Read(authority,retained)
         && (retained.state.recovery.account_scope!=scope || retained.state.recovery.environment!=environment
             || retained.state.intents.config_version!=config))
        { m_running=false; return; }
      report.daily_attempted=true;
      report.daily_result=owner.ObserveDaily(authority,daily,report.daily);
      if(report.daily_result==USTS_S2_OWNER_COMMITTED)
        {
         report.audit_attempted=true;
         report.audit_result=owner.Drain(authority,report.audit_ack);
        }
      report.assessment_required=!report.management_delivered || report.safety.emergency_required
         || !report.daily.accepted || report.daily.emergency_required
         || report.daily_result!=USTS_S2_OWNER_COMMITTED
         || report.audit_result!=USTS_S2_OWNER_COMMITTED || report.audit_ack<1;
      m_running=false;
     }
  };
#endif
