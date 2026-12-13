#include <vector>
#include <utility>
#include <sstream>
const char* gate_name(int gate) {
    const char* values[]={"paper_ready","off","not_selected","feed_offline","day_unverified","daily_drawdown","daily_target","audit_fault","storage_fault","unresolved_outcome","warming_or_gap","spread_cost","no_breakout","below_minimum_unit","individual_risk","aggregate_risk","margin","position_limit","intent_capacity","numeric_bounds"};
    return gate>=0 && gate<20 ? values[gate] : "invalid";
}
long fixture_bid(int scenario,int seed,int instrument,long tick) {
    long second=tick/4,cycle=second%180;
    long move=(cycle<=90 ? cycle : 180-cycle)*8+(tick%4)*2;
    if(scenario==1)move=((second%12)<=6 ? second%12 : 12-second%12)*5+(tick%4);
    if(scenario==2 && second>=45)move=-8000+(second-45)*2;
    return 10000+instrument*1000+move+((tick+instrument*7+seed)%5)-2;
}
void step(UstsPaperSystem &s,int scenario,int seed,int seconds,std::vector<std::pair<long,long>> &curve) {
    for(int n=0;n<seconds*4;n++) {
        long tick=s.now_msc/250+1;
        for(int i=0;i<10;i++) {
            long bid=fixture_bid(scenario,seed,i,tick);
            long spread=(scenario==3 && tick/4%60>=20 && tick/4%60<40) ? 600 : 2;
            UstsPaperPush(s,i,tick*250,bid,bid+spread);
        }
        if(tick%4==0)curve.push_back({s.now_msc,s.equity_cents});
    }
}
void output(const UstsPaperSystem &s,const std::vector<std::pair<long,long>> &curve) {
    std::cout<<"{\"schema_version\":1,\"data_source\":\"synthetic_native_paper\",\"broker_connected\":false,\"order_capability\":false,\"now_msc\":"<<s.now_msc
      <<",\"requested_mode\":\""<<(s.requested_mode ? "Paper":"Off")<<"\",\"context\":"<<s.context<<",\"selected\":"<<s.instruments.active_index
      <<",\"cash_cents\":"<<s.cash_cents<<",\"equity_cents\":"<<s.equity_cents<<",\"peak_cents\":"<<s.peak_cents<<",\"day_start_cents\":"<<s.day_start_cents
      <<",\"target_cents\":"<<s.day_start_cents*16<<",\"realised_cents\":"<<s.realised_cents<<",\"open_risk_cents\":"<<UstsPaperOpenRisk(s)<<",\"margin_cents\":"<<UstsPaperMargin(s)
      <<",\"pending_id\":"<<s.pending_id<<",\"reserved_risk_cents\":"<<s.reserved_risk<<",\"evaluated\":"<<s.evaluated<<",\"accepted\":"<<s.accepted<<",\"refused\":"<<s.refused
      <<",\"feed_online\":"<<(s.feed_online?"true":"false")<<",\"audit_fault\":"<<(s.audit_fault?"true":"false")<<",\"storage_fault\":"<<(s.storage_fault?"true":"false")
      <<",\"day_known\":"<<(s.day_known?"true":"false")<<",\"target_latched\":"<<(s.target_latched?"true":"false")<<",\"drawdown_latched\":"<<(s.drawdown_latched?"true":"false")
      <<",\"lost_events\":"<<s.lost_events<<",\"intent_count\":"<<s.intents.count<<",\"gate\":\""<<gate_name(s.instruments.active_index<0 ? 2:UstsPaperGate(s,s.instruments.active_index))<<"\",\"last_decision\":\""<<gate_name(s.last_gate)<<"\",\"instruments\":[";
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
    std::cout<<"]}\n";
}
int main() {
    long cash;int scenario,seed,count;
    if(!(std::cin>>cash>>scenario>>seed>>count) || scenario<0 || scenario>3 || seed<0 || seed>9999 || count<0 || count>128)return 2;
    UstsPaperSystem state;if(!UstsPaperInit(state,cash))return 2;
    std::vector<std::pair<long,long>> curve{{0,cash}};int elapsed=0;
    for(int i=0;i<count;i++) {
        int command,argument;if(!(std::cin>>command>>argument))return 2;
        if(command==0) {
            if(argument<1 || argument>60 || elapsed+argument>1800)return 2;
            elapsed+=argument;step(state,scenario,seed,argument,curve);
        }else if(!UstsPaperCommand(state,command,argument))return 3;
    }
    string trailing;if(std::cin>>trailing)return 2;
    output(state,curve);return 0;
}
