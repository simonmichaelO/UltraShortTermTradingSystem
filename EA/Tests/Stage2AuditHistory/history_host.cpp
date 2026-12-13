int main(int argc,char** argv) {
    if(argc<2)return 2;
    string command=argv[1];
    if(command=="prepare") {
        auto s=genesis_fixture();UstsS2LifecycleSnapshot previous;previous.valid=false;long saved=0;
        if(UstsS2SaveLifecycleSnapshot(s,previous,2,saved)!=USTS_S2_STORE_READBACK_OK)return 1;
        auto h=empty_history();UstsS2AuditHistory old;old.valid=false;
        return UstsS2SaveAuditHistory(h,old,0,saved)==USTS_S2_STORE_READBACK_OK ? 0 : 1;
    }
    UstsS2DurableLifecycle o;UstsS2InitDurableLifecycle(o);UstsS2AuditHistory h;
    if(command=="drain" && argc==3) {
        if(UstsS2LoadAuditHistory("fixture-account","demo",4,1,1,true,h)!=USTS_S2_STORE_READBACK_OK
            || UstsS2OpenDurableLifecycle("fixture-account","demo",4,3,3,2,3,7,3,true,o)!=USTS_S2_DURABLE_COMMITTED)return 1;
        crashpoint=std::stoi(argv[2]);long attempted=99,ack=99;
        if(UstsS2DrainWithAuditHistory(o,h,true,attempted,ack)!=USTS_S2_HISTORY_DRAIN_COMMITTED || ack!=1 || attempted!=2)return 1;
        if(crashpoint==5)std::_Exit(75);
        return crashpoint==0 ? 0 : 2;
    }
    if(command=="recover" && argc==6) {
        long sg=std::stol(argv[2]),hg=std::stol(argv[3]),hf=std::stol(argv[4]),context=std::stol(argv[5]);
        if(UstsS2LoadAuditHistory("fixture-account","demo",4,hg,hf,true,h)!=USTS_S2_STORE_READBACK_OK
            || UstsS2OpenDurableLifecycle("fixture-account","demo",4,sg,sg,3,3,7,context,true,o)!=USTS_S2_DURABLE_COMMITTED)return 1;
        if(!UstsS2VerifyOwnedAuditHistory(o,h,true))return 1;
        auto &q=o.committed.state.events;
        if(q.count==2) {
            long attempted=99,ack=99;
            if(UstsS2DrainWithAuditHistory(o,h,true,attempted,ack)!=USTS_S2_HISTORY_DRAIN_COMMITTED || ack!=1)return 1;
        }
        auto &s=o.committed.state;
        if(h.count!=1 || s.events.count!=1 || s.events.events[s.events.head].sequence!=2 || o.committed.generation!=6
            || !UstsS2OwnedStateNonAuthorising(s) || !s.lifecycle_fault || !s.storage_fault || !s.storage_pending
            || s.intents.count!=3 || s.intents.rows[2].simulated_outcome!=1 || s.recovery.retained.peak_cents!=15000
            || !s.recovery.retained.target_latched || !s.recovery.retained.drawdown_latched)return 1;
        Print("HOST_HISTORY recovered log/index/queue without skipping a record");return 0;
    }
    if(command=="finish") {
        if(UstsS2LoadAuditHistory("fixture-account","demo",4,2,2,true,h)!=USTS_S2_STORE_READBACK_OK
            || UstsS2OpenDurableLifecycle("fixture-account","demo",4,6,6,4,3,7,5,true,o)!=USTS_S2_DURABLE_COMMITTED)return 1;
        long attempted=99,ack=99;
        return UstsS2DrainWithAuditHistory(o,h,true,attempted,ack)==USTS_S2_HISTORY_DRAIN_COMMITTED && ack==2
            && o.committed.generation==8 && h.generation==3 && o.committed.state.events.count==0 ? 0 : 1;
    }
    if(command=="verify-empty" && argc==4) {
        long sg=std::stol(argv[2]),context=std::stol(argv[3]);
        if(UstsS2LoadAuditHistory("fixture-account","demo",4,3,3,true,h)!=USTS_S2_STORE_READBACK_OK
            || UstsS2OpenDurableLifecycle("fixture-account","demo",4,sg,sg,5,3,7,context,true,o)!=USTS_S2_DURABLE_COMMITTED)return 1;
        long attempted=99,ack=99;auto result=UstsS2DrainWithAuditHistory(o,h,true,attempted,ack);
        if(result==USTS_S2_HISTORY_DRAIN_INVALID && o.fault && !o.ready && ack==0)return 1;
        return result==USTS_S2_HISTORY_DRAIN_EMPTY && ack==0 && o.committed.state.events.count==0 ? 0 : 2;
    }
    return 2;
}
