"""Build the portable no-send kernel, never an MT5 EA or EX5."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Stage2Foundation'))
import check_native_sources as native
EA=HERE.parents[1]
HEADER=EA/'Include/USTS/Integration/UstsPaperSystem.mqh'
INCLUDES=[r'#include <USTS\Data\UstsTickPipeline.mqh>',r'#include <USTS\Instruments\UstsInstrumentManager.mqh>',r'#include <USTS\Execution\UstsNoSendIntents.mqh>']
CALLS={'UstsPaperLog','UstsPaperPositionCount','UstsPaperOpenRisk','UstsPaperMargin','UstsPaperMark','UstsPaperInit','UstsPaperGate','UstsPaperClose','UstsPaperManage','UstsPaperFeatures','UstsPaperEvaluate','UstsPaperPush','UstsPaperCommand','UstsPaperRiskLimits','if','for','return'}

def source():
    native.check_source((HERE/'UstsPaperSystemCompile.mq5').read_text(),[
      '#property description "Tickframe supplied-fiction integration header type-check only; never execute in MT5."',
      r'#include <USTS\Integration\UstsPaperSystem.mqh>'], {'OnStart'})
    native.check_source((HERE/'UstsDecisionPipelineCompile.mq5').read_text(),[
      '#property description "Tickframe supplied-data decision header type-check only; never execute in MT5."',
      r'#include <USTS\Intelligence\UstsDecisionPipeline.mqh>'], {'OnStart'})
    modules=[];calls=set(CALLS)
    for key in ('ticks','instruments'):
        native.combine(native.CASES[key]);calls|=native.CASES[key]['calls']
        modules.append((EA/'Include/USTS'/native.CASES[key]['header']).read_text())
    sys.path.insert(0,str(HERE.parent/'Stage2IntentLifecycle'))
    import check_intent_lifecycle as ledger
    ledger.load();calls|=ledger.LEDGER_CALLS
    modules.append(ledger.LEDGER.read_text())
    header=HEADER.read_text()
    native.check_source(header,['#ifndef USTS_PAPER_SYSTEM_MQH','#define USTS_PAPER_SYSTEM_MQH',*INCLUDES,
      '#define USTS_PAPER_POSITIONS 5','#define USTS_PAPER_BARS 16','#define USTS_PAPER_EVENTS 512','#define USTS_PAPER_TRADES 32','#endif'],calls)
    for include in INCLUDES:
        if header.count(include)!=1:raise ValueError('Unexpected includes')
        header=header.replace(include,'',1)
    decision=(EA/'Include/USTS/Intelligence/UstsDecisionPipeline.mqh').read_text()
    decision_calls={'UstsDecisionAbs','UstsDecisionSign','UstsDecisionWidth','UstsDecisionEmptyBar','UstsDecisionEmptyInsight',
      'UstsDecisionClearInstrument','UstsDecisionInit','UstsDecisionRestart','UstsDecisionStoreBar','UstsDecisionSupplyMinute',
      'UstsDecisionPushQuote','UstsDecisionFrameReady','UstsDecisionAnalyse','UstsDecisionEvaluate','UstsDecisionPush','UstsDecisionEntryGate','UstsDecisionMicro'}
    native.check_source(decision,['#ifndef USTS_DECISION_PIPELINE_MQH','#define USTS_DECISION_PIPELINE_MQH',
      r'#include <USTS\Integration\UstsPaperSystem.mqh>','#define USTS_DECISION_BARS 32','#define USTS_DECISION_FRAMES 4','#endif'],calls|decision_calls)
    decision=decision.replace(r'#include <USTS\Integration\UstsPaperSystem.mqh>','',1)
    execution=(EA/'Include/USTS/Execution/UstsPaperExecution.mqh').read_text()
    execution_calls={'UstsExecInit','UstsExecLog','UstsExecFind','UstsExecFindOp','UstsExecTerminal','UstsExecSpreadCap','UstsExecSlipCap',
      'UstsExecReservedSlots','UstsExecReserve','UstsExecOperationStart','UstsExecSetup','UstsExecGate','UstsExecCancel','UstsExecAmend',
      'UstsExecHoldReport','UstsExecAckSubmit','UstsExecAckAmend','UstsExecAckCancel','UstsExecFillFact','UstsExecObserve','UstsExecRestart','UstsExecSubmit',
      'UstsExecEvaluate','UstsExecAdapter','UstsExecCycle','UstsExecCommand'}
    native.check_source(execution,['#ifndef USTS_PAPER_EXECUTION_MQH','#define USTS_PAPER_EXECUTION_MQH',
      r'#include <USTS\Intelligence\UstsDecisionPipeline.mqh>','#define USTS_EXEC_ORDERS 16','#define USTS_EXEC_FILLS 32',
      '#define USTS_EXEC_OPERATIONS 64','#define USTS_EXEC_EVENTS 128','#endif'],calls|decision_calls|execution_calls)
    execution=execution.replace(r'#include <USTS\Intelligence\UstsDecisionPipeline.mqh>','',1)
    day=(EA/'Include/USTS/Risk/UstsPaperDay.mqh').read_text()
    day_calls={'UstsDayInit','UstsDayLog','UstsDayInvalidate','UstsDayReady','UstsDayObserve','UstsDayCash','UstsDayRestart','UstsDayCycle','UstsDayCommand'}
    native.check_source(day,['#ifndef USTS_PAPER_DAY_MQH','#define USTS_PAPER_DAY_MQH',
      r'#include <USTS\Execution\UstsPaperExecution.mqh>','#define USTS_DAY_EVENTS 64','#define USTS_DAY_HISTORY 16','#endif'],calls|decision_calls|execution_calls|day_calls)
    day=day.replace(r'#include <USTS\Execution\UstsPaperExecution.mqh>','',1)
    native.check_source((HERE/'UstsPaperDayCompile.mq5').read_text(),[
      '#property description "Tickframe supplied-clock day header type-check only; never execute in MT5."',
      r'#include <USTS\Risk\UstsPaperDay.mqh>'], {'OnStart'})
    return native.CPP_SHIM+'\n'.join(modules)+header+decision+execution+day

def compile_kernel(output:Path,*,extra:str|None=None):
    output.parent.mkdir(parents=True,exist_ok=True)
    code=source()+(extra if extra is not None else (HERE/'paper_host.cpp').read_text())
    cpp=output.with_suffix('.cpp');cpp.write_text(code)
    subprocess.run(['g++','-std=c++17','-Wall','-Wextra','-Werror','-Wno-unused-parameter','-pedantic',
      '-fsanitize=undefined','-fno-sanitize-recover=undefined',str(cpp),'-o',str(output)],check=True,capture_output=True,text=True,timeout=60)
    output.with_suffix('.sha256').write_text(sha256(code.encode()).hexdigest()+'\n')
    return output

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=EA.parent/'.paper-build/paper-kernel')
    print(compile_kernel(parser.parse_args().output))
