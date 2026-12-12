// Separate-process, actual host scratch-file exercise. Not an MT5 runtime test.
int main(int argc,char **argv) {
    if(argc!=2) return 2;
    UstsS2RecoveryState s;UstsS2InitRecovery(s,"fixture-account","demo",1,0);
    UstsS2Checkpoint c;UstsS2InitCheckpoint(c);
    c.account_scope="fixture-account";c.environment="demo";
    c.generation=1;c.server_day=100;c.day_start_cents=10000;c.peak_cents=15000;
    if(string(argv[1])=="write") {
        long generation=0;
        if(UstsS2SaveCheckpoint(s,c,generation)!=USTS_S2_STORE_READBACK_OK || generation!=1) return 1;
        UstsS2RestoreCheckpoint(s,c,true); // Supplied test trust, never authorisation.
        c.generation=2;c.target_latched=true;c.drawdown_latched=true;
        if(UstsS2SaveCheckpoint(s,c,generation)!=USTS_S2_STORE_READBACK_OK || generation!=2) return 1;
        Print("HOST_STORE_WRITE 2 generations verified");return 0;
    }
    if(string(argv[1])=="read") {
        s.minimum_generation=2; // Caller-supplied test floor, not derived from directory enumeration.
        if(UstsS2LoadCheckpoint(s,2,c)!=USTS_S2_STORE_READBACK_OK) return 1;
        if(c.generation!=2 || c.peak_cents!=15000 || !c.target_latched || !c.drawdown_latched) return 1;
        if(s.checkpoint_ok || s.reconciled || s.connected || UstsS2RecoveryPrerequisites(s)) return 1;
        Print("HOST_STORE_READ exact generation and latches verified; runtime remains unready");return 0;
    }
    return 2;
}
