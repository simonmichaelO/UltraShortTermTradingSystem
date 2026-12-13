int main(int argc,char** argv) {
    if(argc<2)return 2;
    string command=argv[1];
    if(command=="prepare") {
        auto s=fixture();UstsS2LifecycleSnapshot previous;previous.valid=false;long verified=0;
        return UstsS2SaveLifecycleSnapshot(s,previous,2,verified)==USTS_S2_STORE_READBACK_OK ? 0 : 1;
    }
    UstsS2DurableLifecycle owner;UstsS2InitDurableLifecycle(owner);
    if(command=="drain" && argc==3) {
        if(UstsS2OpenDurableLifecycle("fixture-account","demo",4,3,3,2,3,7,3,true,owner)!=USTS_S2_DURABLE_COMMITTED)return 1;
        host_closes=0;crashpoint=std::stoi(argv[2]);long ack=99;
        if(UstsS2DrainOwnedAudit(owner,ack)!=USTS_S2_AUDIT_DRAIN_COMMITTED || ack!=2)return 1;
        if(crashpoint==5)std::_Exit(75);
        if(crashpoint!=0)return 2;
        Print("HOST_AUDIT log and dequeue committed");return 0;
    }
    if(command=="recover" && argc==4) {
        long generation=std::stol(argv[2]),floor=std::stol(argv[3]);
        if(UstsS2OpenDurableLifecycle("fixture-account","demo",4,generation,floor,3,3,7,4,true,owner)!=USTS_S2_DURABLE_COMMITTED)return 1;
        long ack=99;auto result=UstsS2DrainOwnedAudit(owner,ack);
        if((generation==4 && (result!=USTS_S2_AUDIT_DRAIN_COMMITTED || ack!=2))
            || (generation==5 && (result!=USTS_S2_AUDIT_DRAIN_EMPTY || ack!=0)))return 1;
        auto &s=owner.committed.state;
        if(owner.committed.generation!=6 || !UstsS2OwnedStateNonAuthorising(s) || s.events.count!=0
            || !s.events.audit_fault || !s.lifecycle_fault || !s.storage_fault || !s.storage_pending
            || s.events.next_sequence!=3 || s.events.context!=2 || s.recovery.context!=4
            || s.intents.count!=3 || s.intents.last_request_id!=3 || s.intents.rows[2].simulated_outcome!=1
            || !s.recovery.retained.target_latched || !s.recovery.retained.drawdown_latched
            || s.recovery.retained.peak_cents!=15000)return 1;
        Print("HOST_AUDIT recovered without duplicate log or lost queue state");return 0;
    }
    return 2;
}
