#include <algorithm>
#include <vector>
#include <utility>
#include <sstream>
const char* gate_name(int gate) {
    const char* values[]={"paper_ready","off","not_selected","feed_offline","day_unverified","daily_drawdown","daily_target","audit_fault","storage_fault","unresolved_outcome","warming_or_gap","spread_cost","no_breakout","below_minimum_unit","individual_risk","aggregate_risk","margin","position_limit","intent_capacity","numeric_bounds","frame_warmup_gap","unsuitable_regime","setup_disagreement","tick_disagreement","expected_costs","h1_conflict","micro_warmup","micro_disagreement"};
    return gate>=0 && gate<28 ? values[gate] : "invalid";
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
void step(UstsPaperSystem &s,int scenario,int seed,int seconds,std::vector<std::pair<long,long>> &curve,UstsDecisionBook *book=nullptr) {
    for(int n=0;n<seconds*4;n++) {
        long tick=s.now_msc/250+1;
        for(int i=0;i<10;i++) {
            long bid=fixture_bid(scenario,seed,i,tick);
            long spread=(scenario==3 && tick/4%60>=20 && tick/4%60<40) ? 600 : 2;
            if(book)UstsDecisionPush(s,*book,i,tick*250,decision_origin+tick*250,bid,bid+spread);
            else UstsPaperPush(s,i,tick*250,bid,bid+spread);
        }
        if(tick%4==0)curve.push_back({s.now_msc,s.equity_cents});
    }
}
void output(const UstsPaperSystem &s,const std::vector<std::pair<long,long>> &curve,const UstsDecisionBook *book=nullptr) {
    std::cout<<"{\"schema_version\":1,\"data_source\":\"synthetic_native_paper\",\"broker_connected\":false,\"order_capability\":false,\"now_msc\":"<<s.now_msc
      <<",\"requested_mode\":\""<<(s.requested_mode ? "Paper":"Off")<<"\",\"context\":"<<s.context<<",\"selected\":"<<s.instruments.active_index
      <<",\"cash_cents\":"<<s.cash_cents<<",\"equity_cents\":"<<s.equity_cents<<",\"peak_cents\":"<<s.peak_cents<<",\"day_start_cents\":"<<s.day_start_cents
      <<",\"target_cents\":"<<s.day_start_cents*16<<",\"realised_cents\":"<<s.realised_cents<<",\"open_risk_cents\":"<<UstsPaperOpenRisk(s)<<",\"margin_cents\":"<<UstsPaperMargin(s)
      <<",\"pending_id\":"<<s.pending_id<<",\"reserved_risk_cents\":"<<s.reserved_risk<<",\"evaluated\":"<<s.evaluated<<",\"accepted\":"<<s.accepted<<",\"refused\":"<<s.refused
      <<",\"feed_online\":"<<(s.feed_online?"true":"false")<<",\"audit_fault\":"<<(s.audit_fault?"true":"false")<<",\"storage_fault\":"<<(s.storage_fault?"true":"false")
      <<",\"day_known\":"<<(s.day_known?"true":"false")<<",\"target_latched\":"<<(s.target_latched?"true":"false")<<",\"drawdown_latched\":"<<(s.drawdown_latched?"true":"false")
      <<",\"lost_events\":"<<s.lost_events<<",\"intent_count\":"<<s.intents.count<<",\"gate\":\""<<gate_name(s.instruments.active_index<0 ? 2:(book?UstsDecisionEntryGate(s,*book,s.instruments.active_index):UstsPaperGate(s,s.instruments.active_index)))<<"\",\"last_decision\":\""<<gate_name(s.last_gate)<<"\",\"instruments\":[";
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
                for(int j=0;j<s.trade_count;j++){auto t=s.trades[j];if(t.instrument==i&&t.id>0&&t.id<=32&&book->strategy_for_id[t.id]==strategy){samples++;if(t.pnl_cents>0)wins++;pnl+=t.pnl_cents;}}
                std::cout<<"{\"strategy\":"<<strategy<<",\"samples\":"<<samples<<",\"wins\":"<<wins<<",\"net_cents\":"<<pnl<<'}';
            }
            std::cout<<"]}";
        }
        std::cout<<"],\"position_strategies\":[";bool sep=false;
        for(int j=0;j<5;j++){auto p=s.positions[j];if(!p.open)continue;if(sep)std::cout<<',';sep=true;std::cout<<"{\"id\":"<<p.id<<",\"strategy\":"<<(p.id>0&&p.id<=32?book->strategy_for_id[p.id]:0)<<'}';}
        std::cout<<"]";
    }
    std::cout<<"}\n";
}
int main() {
    long cash;int scenario,seed,count,profile;
    if(!(std::cin>>cash>>scenario>>seed>>count>>profile) || scenario<0 || scenario>3 || seed<0 || seed>9999 || count<0 || count>128 || profile<0 || profile>1)return 2;
    UstsPaperSystem state;if(!UstsPaperInit(state,cash))return 2;
    UstsDecisionBook book;UstsDecisionBook *decision=nullptr;if(profile==1){seed_decision_fixture(book,scenario);decision=&book;}
    std::vector<std::pair<long,long>> curve{{0,cash}};int elapsed=0;
    for(int i=0;i<count;i++) {
        int command,argument;if(!(std::cin>>command>>argument))return 2;
        if(command==0) {
            if(argument<1 || argument>60 || elapsed+argument>1800)return 2;
            elapsed+=argument;step(state,scenario,seed,argument,curve,decision);
        }else {if(!UstsPaperCommand(state,command,argument))return 3;if(command==3 && decision)UstsDecisionRestart(*decision);}
    }
    string trailing;if(std::cin>>trailing)return 2;
    output(state,curve,decision);return 0;
}
