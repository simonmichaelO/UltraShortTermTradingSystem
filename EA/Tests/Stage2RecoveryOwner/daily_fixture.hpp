// Supplied-fiction only. Root binding here is not production authentication.
class DailyFixture : public UstsS2DailyEvidenceSource {
public:
 UstsS2DailyObservation observation;
 int calls=0,fail_at=0,change=0;
 DailyFixture(){UstsS2InitDailyObservation(observation);observation.scope="fixture-account";observation.config=4;
  observation.day=100;observation.observed_msc=3000;observation.equity_cents=16000;
  observation.complete=observation.continuity=observation.cash_complete=true;}
 virtual bool Observe(const UstsS2RecoveryRoot &root,UstsS2DailyObservation &o){
  calls++;o=observation;if(calls==fail_at)return false;
  if(calls==2)switch(change){case 1:o.scope+="x";break;case 2:o.config++;break;case 3:o.day++;break;
   case 4:o.observed_msc++;break;case 5:o.equity_cents++;break;case 6:o.complete=!o.complete;break;
   case 7:o.continuity=!o.continuity;break;case 8:o.cash_complete=!o.cash_complete;break;
   case 9:o.cash_changed=!o.cash_changed;break;case 10:o.flat=!o.flat;break;}
  return root.account_scope=="fixture-account";
 }
};
void daily_seed(FixtureAuthority &a,UstsS2RecoveryOwner &o,ProofFixture &p,DailyFixture &d,int variant=0){
 proof_seed(a,o,p,variant);UstsS2LifecycleSnapshot s;
 if(!o.Read(a,s)){Print("FAILED daily fixture read");std::exit(1);}
 d.observation.day=s.state.recovery.retained.server_day;
}

class ChangingDaily : public DailyFixture {
 FixtureAuthority &authority;
 bool lose_file;
public:
 ChangingDaily(FixtureAuthority &a,bool loss):authority(a),lose_file(loss){}
 virtual bool Observe(const UstsS2RecoveryRoot &root,UstsS2DailyObservation &o){
  bool result=DailyFixture::Observe(root,o);
  if(calls==2){if(lose_file)files.erase(files.begin());else authority.head.revision++;}
  return result;
 }
};
