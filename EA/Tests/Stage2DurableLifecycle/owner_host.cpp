int main(int argc,char** argv) {
    if(argc<2)return 2;
    string command=argv[1];
    if(command=="prepare") {
        auto s=fixture();UstsS2LifecycleSnapshot previous;previous.valid=false;long verified=0;
        if(UstsS2SaveLifecycleSnapshot(s,previous,2,verified)!=USTS_S2_STORE_READBACK_OK || verified!=3)return 1;
        return 0;
    }
    UstsS2DurableLifecycle owner;UstsS2InitDurableLifecycle(owner);
    if(command=="transition" && argc==3) {
        if(UstsS2OpenDurableLifecycle("fixture-account","demo",4,3,3,2,3,7,3,true,owner)!=USTS_S2_DURABLE_COMMITTED)return 1;
        host_closes=0;crashpoint=std::stoi(argv[2]);
        UstsS2IntentProposal p;p.account_scope="fixture-account";p.environment="demo";p.config_version=4;
        p.context=3;p.request_id=4;p.observed_msc=1100;p.kind=USTS_S2_INTENT_PROTECT;p.instrument_index=0;p.reference_id=999;
        int decision=99;
        if(UstsS2CommitManagementProposal(owner,p,decision)!=USTS_S2_DURABLE_COMMITTED || decision!=USTS_S2_INTENT_OK)return 1;
        if(crashpoint==5)std::_Exit(75); // committed, reply lost
        if(crashpoint!=0)return 2;
        Print("HOST_OWNER transition committed generation 5");return 0;
    }
    if(command=="recover" && argc==5) {
        long generation=std::stol(argv[2]),floor=std::stol(argv[3]),id_floor=std::stol(argv[4]);
        auto result=UstsS2OpenDurableLifecycle("fixture-account","demo",4,generation,floor,3,id_floor,7,4,true,owner);
        if(result!=USTS_S2_DURABLE_COMMITTED)return 1;
        auto &s=owner.committed.state;
        if(owner.committed.generation!=generation+1 || !UstsS2OwnedStateNonAuthorising(s)
            || s.recovery.context!=4 || s.intents.last_request_id!=4 || s.intents.count!=4
            || s.intents.rows[3].state!=USTS_S2_INTENT_UNRESOLVED || s.intents.rows[3].proposal.context!=3
            || s.intents.rows[2].simulated_outcome!=1 || s.events.count!=1 || s.events.next_sequence!=3
            || !s.events.audit_fault || !s.lifecycle_fault || !s.storage_fault || !s.storage_pending
            || s.storage_attempt!=1 || s.recovery.retained.peak_cents!=15000
            || !s.recovery.retained.target_latched || !s.recovery.retained.drawdown_latched)return 1;
        UstsS2IntentProposal duplicate=s.intents.rows[3].proposal;duplicate.context=4;
        int decision=99;
        if(UstsS2CommitManagementProposal(owner,duplicate,decision)!=USTS_S2_DURABLE_REFUSED
            || decision!=USTS_S2_INTENT_STALE || owner.committed.generation!=generation+1)return 1;
        Print("HOST_OWNER recovered unresolved intent without duplicate acceptance or authority");return 0;
    }
    return 2;
}
