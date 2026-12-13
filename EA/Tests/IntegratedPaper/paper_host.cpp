#include <algorithm>
#include <vector>
#include <utility>
#include <sstream>
const char* gate_name(int gate) {
    const char* values[]={"paper_ready","off","not_selected","feed_offline","day_unverified","daily_drawdown","daily_target","audit_fault","storage_fault","unresolved_outcome","warming_or_gap","spread_cost","no_breakout","below_minimum_unit","individual_risk","aggregate_risk","margin","position_limit","intent_capacity","numeric_bounds","frame_warmup_gap","unsuitable_regime","setup_disagreement","tick_disagreement","expected_costs","h1_conflict","micro_warmup","micro_disagreement","pending_for_instrument","reserved","execution_fault","reserved_position_limit","execution_capacity","stale_exposure_mark","rejected_setup"};
    return gate>=0 && gate<35 ? values[gate] : "invalid";
}
long fixture_bid(int scenario,int seed,int instrument,long tick) {
    long second=tick/4,cycle=second%180;
    long move=(cycle<=90 ? cycle : 180-cycle)*8+(tick%4)*2;
    if(scenario==1)move=((second%12)<=6 ? second%12 : 12-second%12)*5+(tick%4);
    if(scenario==2 && second>=45)move=-8000+(second-45)*2;
    return 10000+instrument*1000+move+((tick+instrument*7+seed)%5)-2;
}
const long decision_origin=86400000;
void seed_decision_fixture(UstsDecisionBook &book,int scenario) {
    UstsDecisionInit(book);
    for(int i=0;i<10;i++)for(int minute=1;minute<=1440;minute++) {
        long base=10000+i*1000;
        auto mark=[&](int m){long phase=m%12;return scenario==1 ? base+(phase<=6 ? phase:12-phase)*4:base-1440+m;};
        UstsDecisionBar b;b.end_msc=minute*60000L;b.open=mark(minute-1);b.close=mark(minute);
        b.high=std::max(b.open,b.close)+2;b.low=std::min(b.open,b.close)-2;b.ticks=240;
        if(!UstsDecisionSupplyMinute(book,i,b,decision_origin))throw std::runtime_error("Decision history fixture refused");
    }
}
void step(UstsPaperSystem &s,int scenario,int seed,int seconds,std::vector<std::pair<long,long>> &curve,UstsDecisionBook *book=nullptr,UstsExecBook *execution=nullptr,UstsDayBook *day=nullptr) {
    UstsDecisionBook empty; if(execution&&!book)UstsDecisionInit(empty);
    for(int n=0;n<seconds*4;n++) {
        long tick=s.now_msc/250+1;
        for(int i=0;i<10;i++) {
            long bid=fixture_bid(scenario,seed,i,tick);
            long spread=(scenario==3 && tick/4%60>=20 && tick/4%60<40) ? 600 : 2;
            int selected=s.instruments.active_index; if(execution)s.instruments.active_index=-1;
            if(book)UstsDecisionPush(s,*book,i,tick*250,decision_origin+tick*250,bid,bid+spread);
            else UstsPaperPush(s,i,tick*250,bid,bid+spread);
            if(execution)s.instruments.active_index=selected;
        }
        if(day)UstsDayCycle(s,*day,*execution,86340000+s.now_msc);
        if(execution){UstsExecCycle(s,book?*book:empty,book!=nullptr,*execution);}
        if(tick%4==0)curve.push_back({s.now_msc,s.equity_cents});
    }
}
int position_strategy(long id,const UstsDecisionBook *book,const UstsExecBook *execution) {
    if(execution)for(int f=0;f<execution->fill_count;f++)if(execution->fills[f].position_id==id){int n=UstsExecFind(*execution,execution->fills[f].order_id);return n>=0?execution->orders[n].strategy:0;}
    return book&&id>0&&id<=32?book->strategy_for_id[id]:0;
}
void execution_output(const UstsPaperSystem &s,const UstsExecBook &w) {
    std::cout<<",\"execution_profile\":\"supplied_lifecycle\",\"execution_source\":\"bounded_private_fiction_not_broker\",\"execution_fault\":"<<(w.fault?"true":"false")
      <<",\"execution_hold\":"<<(w.hold?"true":"false")<<",\"reserved_slots\":"<<UstsExecReservedSlots(w)<<",\"unapplied_reports\":"<<w.unapplied_reports
      <<",\"execution_lost_events\":"<<w.lost_events<<",\"execution_orders\":[";
    for(int i=0;i<w.order_count;i++){if(i)std::cout<<',';auto o=w.orders[i];std::cout<<"{\"id\":"<<o.id<<",\"context\":"<<o.context<<",\"instrument\":"<<o.instrument
      <<",\"side\":"<<o.side<<",\"kind\":"<<o.kind<<",\"strategy\":"<<o.strategy<<",\"state\":"<<o.state<<",\"units\":"<<o.units<<",\"filled\":"<<o.filled
      <<",\"remaining\":"<<o.remaining<<",\"retired\":"<<o.retired<<",\"requested_price\":"<<o.requested_price<<",\"effective_trigger\":"<<(w.operations[UstsExecFindOp(w,o.submit_op)].state==1&&w.operations[UstsExecFindOp(w,o.submit_op)].outcome==1?std::to_string(o.trigger):"null")<<",\"stop\":"<<o.stop
      <<",\"worst_entry\":"<<o.worst_entry<<",\"expires_msc\":"<<o.expires_msc<<",\"uncertain\":"<<(o.uncertain?"true":"false")<<",\"retry_parent\":"<<o.retry_parent
      <<",\"retry_count\":"<<o.retry_count<<",\"retry_used\":"<<(o.retry_used?"true":"false")<<",\"submit_op\":"<<o.submit_op<<",\"cancel_op\":"<<o.cancel_op<<",\"amend_op\":"<<o.amend_op<<'}';}
    std::cout<<"],\"execution_operations\":[";
    for(int i=0;i<w.operation_count;i++){if(i)std::cout<<',';auto p=w.operations[i];std::cout<<"{\"id\":"<<p.id<<",\"order_id\":"<<p.order_id<<",\"context\":"<<p.context<<",\"kind\":"<<p.kind<<",\"state\":"<<p.state<<",\"price\":"<<p.price<<",\"outcome\":"<<p.outcome<<",\"requested_msc\":"<<p.requested_msc<<'}';}
    std::cout<<"],\"execution_fills\":[";
    for(int i=0;i<w.fill_count;i++){if(i)std::cout<<',';auto f=w.fills[i];std::cout<<"{\"nonce\":"<<f.nonce<<",\"order_id\":"<<f.order_id<<",\"position_id\":"<<f.position_id<<",\"instrument\":"<<f.instrument<<",\"context\":"<<f.original_context<<",\"units\":"<<f.units<<",\"price\":"<<f.price<<",\"observed_msc\":"<<f.observed_msc<<'}';}
    std::cout<<"],\"execution_report_overflow\":"<<w.report_overflow<<",\"execution_held_reports\":[";
    for(int i=0;i<w.report_count;i++){if(i)std::cout<<',';auto f=w.held_reports[i];std::cout<<"{\"nonce\":"<<f.nonce<<",\"order_id\":"<<f.order_id<<",\"instrument\":"<<f.instrument<<",\"context\":"<<f.original_context<<",\"units\":"<<f.units<<",\"price\":"<<f.price<<",\"observed_msc\":"<<f.observed_msc<<'}';}
    std::cout<<"],\"execution_events\":[";
    for(int i=0;i<w.event_count;i++){if(i)std::cout<<',';auto e=w.events[i];std::cout<<"{\"sequence\":"<<e.sequence<<",\"msc\":"<<e.msc<<",\"order_id\":"<<e.order_id<<",\"kind\":"<<e.kind<<",\"units\":"<<e.units<<",\"price\":"<<e.price<<",\"reason\":"<<e.reason<<'}';}
    std::cout<<"]";(void)s;
}
void day_output(const UstsPaperSystem &s,const UstsDayBook &b) {
    std::cout<<",\"day_profile\":\"boundary_replay\",\"day_source\":\"supplied_clock_fiction_not_broker\",\"broker_day_key\":"<<b.day_key
      <<",\"supplied_server_msc\":"<<b.observed_server_msc<<",\"day_coverage_known\":"<<(b.coverage_known?"true":"false")<<",\"day_reason\":"<<b.reason
      <<",\"clock_online\":"<<(b.clock_online?"true":"false")<<",\"clock_fault\":"<<(b.clock_fault?"true":"false")<<",\"day_audit_fault\":"<<(b.audit_fault?"true":"false")
      <<",\"cash_policy_hold\":"<<(b.policy_hold?"true":"false")<<",\"deposits_reported_cents\":"<<b.deposits_reported<<",\"withdrawals_reported_cents\":"<<b.withdrawals_reported
      <<",\"day_realised_cents\":"<<s.realised_cents-b.realised_start<<",\"day_lost_events\":"<<b.lost_events<<",\"day_history\":[";
    for(int i=0;i<b.history_count;i++){if(i)std::cout<<',';auto h=b.history[i];std::cout<<"{\"day_key\":"<<h.day_key<<",\"start_cents\":"<<h.start<<",\"peak_cents\":"<<h.peak<<",\"closing_cents\":"<<h.closing<<",\"realised_cents\":"<<h.realised<<",\"known\":"<<(h.known?"true":"false")<<",\"target_latched\":"<<(h.target?"true":"false")<<",\"drawdown_latched\":"<<(h.drawdown?"true":"false")<<'}';}
    std::cout<<"],\"cash_reports\":[";
    for(int i=0;i<b.cash_count;i++){if(i)std::cout<<',';auto c=b.cash[i];std::cout<<"{\"nonce\":"<<c.nonce<<",\"direction\":"<<c.direction<<",\"cents\":"<<c.cents<<",\"observed_msc\":"<<c.observed_msc<<'}';}
    std::cout<<"],\"day_events\":[";
    for(int i=0;i<b.event_count;i++){if(i)std::cout<<',';auto e=b.events[i];std::cout<<"{\"sequence\":"<<e.sequence<<",\"msc\":"<<e.msc<<",\"kind\":"<<e.kind<<",\"reason\":"<<e.reason<<",\"reference\":"<<e.reference<<'}';}
    std::cout<<"]";
}
void output(const UstsPaperSystem &s,const std::vector<std::pair<long,long>> &curve,const UstsDecisionBook *book=nullptr,const UstsExecBook *execution=nullptr,const UstsDayBook *day=nullptr) {
    std::cout<<"{\"schema_version\":1,\"data_source\":\"synthetic_native_paper\",\"broker_connected\":false,\"order_capability\":false,\"now_msc\":"<<s.now_msc
      <<",\"requested_mode\":\""<<(s.requested_mode ? "Paper":"Off")<<"\",\"context\":"<<s.context<<",\"selected\":"<<s.instruments.active_index
      <<",\"cash_cents\":"<<s.cash_cents<<",\"equity_cents\":"<<s.equity_cents<<",\"peak_cents\":"<<s.peak_cents<<",\"day_start_cents\":"<<s.day_start_cents
      <<",\"target_cents\":"<<s.day_start_cents*16<<",\"realised_cents\":"<<s.realised_cents<<",\"open_risk_cents\":"<<UstsPaperOpenRisk(s)<<",\"margin_cents\":"<<UstsPaperMargin(s)
      <<",\"pending_id\":"<<s.pending_id<<",\"reserved_risk_cents\":"<<s.reserved_risk<<",\"evaluated\":"<<s.evaluated<<",\"accepted\":"<<s.accepted<<",\"refused\":"<<s.refused
      <<",\"feed_online\":"<<(s.feed_online?"true":"false")<<",\"audit_fault\":"<<(s.audit_fault?"true":"false")<<",\"storage_fault\":"<<(s.storage_fault?"true":"false")
      <<",\"day_known\":"<<(s.day_known?"true":"false")<<",\"target_latched\":"<<(s.target_latched?"true":"false")<<",\"drawdown_latched\":"<<(s.drawdown_latched?"true":"false")
      <<",\"lost_events\":"<<s.lost_events<<",\"intent_count\":"<<s.intents.count<<",\"gate\":\""<<gate_name(s.instruments.active_index<0 ? 2:(execution?UstsExecGate(s,book?*book:UstsDecisionBook{},book!=nullptr,*execution,s.instruments.active_index,false):(book?UstsDecisionEntryGate(s,*book,s.instruments.active_index):UstsPaperGate(s,s.instruments.active_index))))<<"\",\"last_decision\":\""<<gate_name(s.last_gate)<<"\",\"instruments\":[";
    for(int i=0;i<10;i++) {
        if(i)std::cout<<',';
        auto f=s.features[i];std::cout<<"{\"index\":"<<i<<",\"name\":\""<<UstsS2CanonicalName(i)<<"\",\"bid\":"<<s.bid[i]<<",\"ask\":"<<s.ask[i]<<",\"last_quote_msc\":"<<s.feeds[i].last_msc<<",\"bars\":"<<s.bar_count[i]
          <<",\"direction\":"<<f.direction<<",\"regime\":"<<f.regime<<",\"momentum\":"<<f.momentum<<",\"mean_range\":"<<f.mean_range<<",\"deviation_bp\":"<<f.deviation_bp<<",\"tick_count\":"<<f.tick_count<<",\"spread\":"<<f.spread<<",\"prior_high\":"<<f.prior_high<<",\"prior_low\":"<<f.prior_low<<'}';
    }
    std::cout<<"],\"positions\":[";bool comma=false;
    for(int i=0;i<5;i++) {auto p=s.positions[i];if(!p.open)continue;if(comma)std::cout<<',';comma=true;
        long mark=p.side==1 ? s.bid[p.instrument] : s.ask[p.instrument];
        std::cout<<"{\"id\":"<<p.id<<",\"instrument\":"<<p.instrument<<",\"side\":"<<p.side<<",\"entry\":"<<p.entry<<",\"stop\":"<<p.stop<<",\"target\":"<<p.target<<",\"units\":"<<p.units<<",\"opened_msc\":"<<p.opened_msc<<",\"pnl_cents\":"<<p.side*(mark-p.entry)*p.units<<'}';}
    std::cout<<"],\"trades\":[";
    for(int i=0;i<s.trade_count;i++){auto t=s.trades[i];if(i)std::cout<<',';std::cout<<"{\"id\":"<<t.id<<",\"instrument\":"<<t.instrument<<",\"side\":"<<t.side<<",\"entry\":"<<t.entry<<",\"exit\":"<<t.exit_price<<",\"units\":"<<t.units<<",\"pnl_cents\":"<<t.pnl_cents<<",\"msc\":"<<t.closed_msc<<",\"reason\":"<<t.reason<<'}';}
    std::cout<<"],\"events\":[";
    for(int i=0;i<s.event_count;i++){auto e=s.events[i];if(i)std::cout<<',';std::cout<<"{\"sequence\":"<<e.sequence<<",\"msc\":"<<e.msc<<",\"kind\":"<<e.kind<<",\"instrument\":"<<e.instrument<<",\"reason\":"<<e.reason<<",\"reference\":"<<e.reference<<'}';}
    std::cout<<"],\"curve\":[";int stride=static_cast<int>(curve.size()/240+1);comma=false;
    for(std::size_t i=0;i<curve.size();i++){if(i%stride!=0 && i+1!=curve.size())continue;if(comma)std::cout<<',';comma=true;std::cout<<'['<<curve[i].first<<','<<curve[i].second<<']';}
    std::cout<<"],\"intents\":[";
    for(int i=0;i<s.intents.count;i++){auto r=s.intents.rows[i];if(i)std::cout<<',';std::cout<<"{\"id\":"<<r.proposal.request_id<<",\"context\":"<<r.proposal.context<<",\"instrument\":"<<r.proposal.instrument_index<<",\"state\":"<<r.state<<",\"simulated_outcome\":"<<r.simulated_outcome<<'}';}
    std::cout<<"]";
    if(book) {
        std::cout<<",\"decision_profile\":\"multiframe_research\",\"history_source\":\"supplied_fiction_24h_M1_fixture\",\"history_origin_msc\":86400000,\"win_probability\":null,\"decision_qualification\":\"Uncalibrated supplied-data research rules; not qualified trading intelligence.\",\"decision_instruments\":[";
        for(int i=0;i<10;i++) {
            if(i)std::cout<<',';
            const auto &v=book->insight[i];
            std::cout<<"{\"instrument\":"<<i<<",\"gate\":\""<<gate_name(v.gate)<<"\",\"strategy\":"<<v.strategy<<",\"direction\":"<<v.direction<<",\"regime\":"<<v.regime
              <<",\"h1_known\":"<<(v.h1_known?"true":"false")<<",\"h1_bias\":"<<v.h1_bias<<",\"structure_high\":"<<v.structure_high<<",\"structure_low\":"<<v.structure_low
              <<",\"mean\":"<<v.mean<<",\"mad\":"<<v.mad<<",\"atr\":"<<v.atr<<",\"net_move\":"<<v.net_move<<",\"path\":"<<v.path<<",\"tick_delta\":"<<v.tick_delta
              <<",\"micro_ready\":"<<(v.micro_ready?"true":"false")<<",\"micro5_momentum\":"<<v.micro5_momentum<<",\"micro10_momentum\":"<<v.micro10_momentum<<",\"tick_acceleration\":"<<v.tick_acceleration<<",\"ticks_per_second\":"<<v.ticks_per_second<<",\"target_gross_unit\":"<<v.target_gross_unit<<",\"stop_price\":"<<v.stop_price<<",\"roundtrip_cost_unit\":"<<v.roundtrip_cost_unit<<",\"frames\":[";
            for(int f=0;f<4;f++){if(f)std::cout<<',';int k=i*4+f;std::cout<<"{\"width_msc\":"<<UstsDecisionWidth(f)<<",\"closed\":"<<book->counts[k]<<",\"last_end_msc\":"<<(book->counts[k]?book->bars[k*32+book->counts[k]-1].end_msc:0)<<'}';}
            std::cout<<"],\"strategy_outcomes\":[";
            for(int strategy=1;strategy<=3;strategy++) {
                if(strategy>1)std::cout<<',';
                long samples=0,wins=0,pnl=0;
                for(int j=0;j<s.trade_count;j++){auto t=s.trades[j];if(t.instrument==i&&position_strategy(t.id,book,execution)==strategy){samples++;if(t.pnl_cents>0)wins++;pnl+=t.pnl_cents;}}
                std::cout<<"{\"strategy\":"<<strategy<<",\"samples\":"<<samples<<",\"wins\":"<<wins<<",\"net_cents\":"<<pnl<<'}';
            }
            std::cout<<"]}";
        }
        std::cout<<"],\"position_strategies\":[";bool sep=false;
        for(int j=0;j<5;j++){auto p=s.positions[j];if(!p.open)continue;if(sep)std::cout<<',';sep=true;std::cout<<"{\"id\":"<<p.id<<",\"strategy\":"<<position_strategy(p.id,book,execution)<<'}';}
        std::cout<<"]";
    }
    if(execution)execution_output(s,*execution);
    if(day)day_output(s,*day);
    std::cout<<"}\n";
}
int main() {
    long cash;int scenario,seed,count,profile;
    if(!(std::cin>>cash>>scenario>>seed>>count>>profile) || scenario<0 || scenario>3 || seed<0 || seed>9999 || count<0 || count>128 || profile<0 || profile>7 || (profile>=4 && profile%4<2))return 2;
    UstsPaperSystem state;if(!UstsPaperInit(state,cash))return 2;
    UstsDecisionBook book;UstsDecisionInit(book);UstsDecisionBook *decision=nullptr;if(profile%2==1){seed_decision_fixture(book,scenario);decision=&book;}
    UstsExecBook lifecycle;UstsExecInit(lifecycle);UstsExecBook *execution=profile%4>=2?&lifecycle:nullptr;
    UstsDayBook daily;UstsDayBook *day=profile>=4?&daily:nullptr;if(day)UstsDayInit(state,*day);
    std::vector<std::pair<long,long>> curve{{0,cash}};int elapsed=0;
    for(int i=0;i<count;i++) {
        int command,argument;if(!(std::cin>>command>>argument))return 2;
        if(command==0) {
            if(argument<1 || argument>60 || elapsed+argument>1800)return 2;
            elapsed+=argument;step(state,scenario,seed,argument,curve,decision,execution,day);
        }else {if(day){if(!UstsDayCommand(state,book,decision!=nullptr,*execution,*day,command,argument))return 3;}else if(execution){if(!UstsExecCommand(state,book,decision!=nullptr,*execution,command,argument))return 3;}else{if(!UstsPaperCommand(state,command,argument))return 3;if(command==3 && decision)UstsDecisionRestart(*decision);}}
    }
    string trailing;if(std::cin>>trailing)return 2;
    output(state,curve,decision,execution,day);return 0;
}
