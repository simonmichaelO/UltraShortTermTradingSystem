int main(int argc,char** argv) {
    if(argc!=2)return 2;
    UstsS2LifecycleSnapshot previous;previous.valid=false;
    if(string(argv[1])=="write") {
        for(long gen=2;gen<=3;gen++) {
            auto snap=fixture(gen);long verified=0;
            if(UstsS2SaveLifecycleSnapshot(snap,previous,gen-1,verified)!=USTS_S2_STORE_READBACK_OK || verified!=gen)return 1;
            previous=snap;
        }
        Print("HOST_SNAPSHOT writer saved generations 2 and 3");return 0;
    }
    if(string(argv[1])!="read")return 2;
    UstsS2LifecycleSnapshot snap;
    if(UstsS2LoadLifecycleSnapshot("fixture-account","demo",4,3,3,snap)!=USTS_S2_STORE_READBACK_OK)return 1;
    UstsS2FoundationLifecycle cold;UstsS2InitColdTarget(cold);
    if(!restore(snap,cold) || cold.mode!=USTS_S2_LOCAL_OFF || cold.instruments.active_index!=-1
        || cold.recovery.connected || cold.recovery.reconciled || cold.recovery.checkpoint_ok || cold.storage_verified
        || cold.intents.last_request_id!=3 || cold.intents.count!=3 || UstsS2UnresolvedIntents(cold.intents)!=2
        || cold.intents.rows[2].simulated_outcome!=1 || cold.recovery.retained.peak_cents!=15000
        || !cold.recovery.retained.target_latched || !cold.recovery.retained.drawdown_latched
        || !cold.storage_fault || !cold.storage_pending || cold.storage_attempt!=1 || cold.storage_expected_generation!=8
        || !cold.lifecycle_fault || !cold.events.audit_fault || cold.events.context!=2 || cold.events.count!=1
        || cold.events.events[0].sequence!=2 || cold.events.next_sequence!=3 || cold.recovery.context!=3)return 1;
    Print("HOST_SNAPSHOT separate reader recovered facts and revoked runtime proofs");return 0;
}
