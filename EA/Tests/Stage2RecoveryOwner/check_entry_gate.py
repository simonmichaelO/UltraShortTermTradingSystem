"""Integrated native pre-trade entry risk & sizing gate; no order sender or broker evidence."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_management_cycle as managed
owner=managed.owner
FEED_HEADER=owner.ROOT.parent/'Integration/UstsFeedManagementCycle.mqh'
FEED_INCLUDES=[r'#include <USTS\Integration\UstsManagementCycle.mqh>',r'#include <USTS\Data\UstsQuoteIngress.mqh>']
MUTATIONS=[
 ('unlock live send flag','r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=true;','r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=false;'),
 ('unlock entry blocked flag','r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=true;','r.evaluated=false; r.entry_blocked=false; r.live_send_blocked=true;'),
 ('skip management delivery check','|| !cycle.feed.management.management_delivered','|| false'),
 ('skip audit ack check','|| cycle.feed.management.audit_ack<1','|| false'),
 ('skip incomplete risk check','|| !safety.risk_complete','|| false'),
 ('skip incomplete margin check','|| !safety.margin_complete','|| false'),
 ('skip incomplete slots check','|| !safety.slots_complete','|| false'),
 ('skip target latched snapshot check','|| retained.state.recovery.retained.target_latched','|| false'),
 ('skip drawdown latched snapshot check','|| retained.state.recovery.retained.drawdown_latched','|| false'),
 ('skip unresolved intents check','|| UstsS2UnresolvedIntents(retained.state.intents)!=0','|| false'),
 ('skip fresh feature check','|| !UstsS2GateFeaturesReady(cycle.features)','|| false'),
 ('skip session check','UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_SESSION);','if(false) UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_SESSION);'),
 ('allow session end boundary','|| ctx.observed_msc>=ctx.session_end_msc','|| ctx.observed_msc>ctx.session_end_msc'),
 ('skip calendar check','UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_CALENDAR);','if(false) UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_CALENDAR);'),
 ('skip reliability check','UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_RELIABILITY);','if(false) UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_RELIABILITY);'),
 ('allow spread above ceiling','|| ctx.spread_ticks>ctx.max_spread_ticks','|| ctx.spread_ticks>ctx.max_spread_ticks+1'),
 ('allow cost equal to gross','|| cost_sum>=ctx.expected_gross_cents','|| cost_sum>ctx.expected_gross_cents'),
 ('allow mismatched valuation lot','|| ctx.valuation_lot_e6!=floored','|| false'),
 ('allow 10pct ceiling plus one','if(cap10<1 || cand_risk>cap10)','if(cap10<1 || cand_risk>cap10+1)'),
 ('allow 40pct ceiling plus one','if(cap40<1 || proj_agg>cap40)','if(cap40<1 || proj_agg>cap40+1)'),
 ('allow 70pct margin plus one','if(cap70<1 || proj_marg>cap70)','if(cap70<1 || proj_marg>cap70+1)'),
 ('allow six simultaneous slots','if(proj_slots>USTS_S2_GATE_MAX_SLOTS)','if(proj_slots>USTS_S2_GATE_MAX_SLOTS+1)'),
 ('skip second read confirmation','if(!source.Observe(confirmed) || !UstsS2SameEntryContext(ctx,confirmed))','if(false && (!source.Observe(confirmed) || !UstsS2SameEntryContext(ctx,confirmed)))'),
 ('allow cycle reentrancy','if(m_running) return;','if(false) return;'),
 ('evaluate gate on non-selected slot','if(selected_instrument>=0 && selected_instrument<10 && active==selected_instrument)','if(selected_instrument>=0 && selected_instrument<10)'),
]
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 pure,adapters,fixture,source,cycle=managed.load()
 owner.native.combine(owner.native.CASES['ticks'])
 pipeline=(owner.ROOT.parent/'Data/UstsTickPipeline.mqh').read_text(encoding='ascii')
 ingress=(owner.ROOT.parent/'Data/UstsQuoteIngress.mqh').read_text(encoding='ascii')
 ingress_inc=r'#include <USTS\Data\UstsTickPipeline.mqh>'
 if ingress.count(ingress_inc)!=1:raise AssertionError('Ingress include nonunique')
 ingress_calls=owner.native.CASES['ticks']['calls']|{'UstsS2InitIngressBatch','UstsS2InitIngressReport','UstsS2InitQuoteIngress','UstsS2SameIngressBatch','UstsS2IngressFault','UstsS2IngestQuotes','Observe','StringLen'}
 owner.native.check_source(ingress,['#ifndef USTS_S2_QUOTE_INGRESS_MQH','#define USTS_S2_QUOTE_INGRESS_MQH',ingress_inc,'#define USTS_S2_INGRESS_CAPACITY 64','#define USTS_S2_INGRESS_LONG_MAX 9223372036854775807','#endif'],ingress_calls)
 ingress=ingress.replace(ingress_inc,'',1)
 feed=FEED_HEADER.read_text(encoding='ascii')
 feed_calls=owner.CALLS|ingress_calls|{'UstsS2InitFeedCycleReport','UstsS2InitManagementCycleReport','UstsS2FeedManagementCycle','Configure','FeedStatus','Run','Select'}
 owner.native.check_source(feed,['#ifndef USTS_S2_FEED_MANAGEMENT_CYCLE_MQH','#define USTS_S2_FEED_MANAGEMENT_CYCLE_MQH',*FEED_INCLUDES,'#endif'],feed_calls)
 for directive in FEED_INCLUDES:
  if feed.count(directive)!=1:raise AssertionError('Feed include nonunique')
  feed=feed.replace(directive,'',1)
 features=(owner.ROOT.parent/'Intelligence/UstsCompletedFeatures.mqh').read_text(encoding='ascii')
 market=(owner.ROOT.parent/'Integration/UstsMarketFeatureCycle.mqh').read_text(encoding='ascii')
 feature_inc=r'#include <USTS\Data\UstsQuoteIngress.mqh>'
 market_incs=[r'#include <USTS\Integration\UstsFeedManagementCycle.mqh>',r'#include <USTS\Intelligence\UstsCompletedFeatures.mqh>']
 feature_calls=feed_calls|{'UstsS2InitFeatureFrame','UstsS2InitFeatureReport','UstsS2ClearFeatureWindows','UstsS2FeatureWidth','UstsS2FeatureAdd','UstsS2FeatureDistance','UstsS2FeatureBucketValid','UstsS2BuildFeatureFrame','UstsS2CompletedFeatures','Fault','Invalidate','Inspect','State','Consume','UstsS2InitMarketFeatureReport','UstsS2MarketFeatureCycle','FeatureState'}
 owner.native.check_source(features,['#ifndef USTS_S2_COMPLETED_FEATURES_MQH','#define USTS_S2_COMPLETED_FEATURES_MQH',feature_inc,'#define USTS_S2_FEATURE_BUCKETS 8','#endif'],feature_calls)
 owner.native.check_source(market,['#ifndef USTS_S2_MARKET_FEATURE_CYCLE_MQH','#define USTS_S2_MARKET_FEATURE_CYCLE_MQH',*market_incs,'#endif'],feature_calls)
 if features.count(feature_inc)!=1:raise AssertionError('Features include nonunique')
 features=features.replace(feature_inc,'',1)
 for directive in market_incs:
  if market.count(directive)!=1:raise AssertionError('Market include nonunique')
  market=market.replace(directive,'',1)
 gate=(owner.ROOT.parent/'Risk/UstsEntryRiskGate.mqh').read_text(encoding='ascii')
 gate_cycle=(owner.ROOT.parent/'Integration/UstsEntryGateCycle.mqh').read_text(encoding='ascii')
 gate_inc=r'#include <USTS\Integration\UstsMarketFeatureCycle.mqh>'
 gate_cycle_inc=r'#include <USTS\Risk\UstsEntryRiskGate.mqh>'
 gate_directives=[
  '#ifndef USTS_S2_ENTRY_RISK_GATE_MQH','#define USTS_S2_ENTRY_RISK_GATE_MQH',gate_inc,
  '#define USTS_S2_GATE_MAX_SLOTS 5','#define USTS_S2_GATE_LOT_MAX 1000000000000',
  '#define USTS_S2_GATE_VETO_CONTEXT 1','#define USTS_S2_GATE_VETO_MANAGEMENT 2',
  '#define USTS_S2_GATE_VETO_SAFETY 4','#define USTS_S2_GATE_VETO_DAILY 8',
  '#define USTS_S2_GATE_VETO_LIFECYCLE 16','#define USTS_S2_GATE_VETO_INSTRUMENT 32',
  '#define USTS_S2_GATE_VETO_FEATURES 64','#define USTS_S2_GATE_VETO_SOURCE 128',
  '#define USTS_S2_GATE_VETO_SESSION 256','#define USTS_S2_GATE_VETO_CALENDAR 512',
  '#define USTS_S2_GATE_VETO_RELIABILITY 1024','#define USTS_S2_GATE_VETO_SPREAD 2048',
  '#define USTS_S2_GATE_VETO_STOP_COST 4096','#define USTS_S2_GATE_VETO_VOLUME 8192',
  '#define USTS_S2_GATE_VETO_INDIVIDUAL 16384','#define USTS_S2_GATE_VETO_AGGREGATE 32768',
  '#define USTS_S2_GATE_VETO_MARGIN 65536','#define USTS_S2_GATE_VETO_SLOTS 131072',
  '#define USTS_S2_GATE_VETO_ARITHMETIC 262144',
  '#define USTS_S2_SESSION_UNKNOWN 0','#define USTS_S2_SESSION_OPEN 1',
  '#define USTS_S2_SESSION_CLOSED 2','#define USTS_S2_SESSION_CLOSE_ONLY 3',
  '#define USTS_S2_SESSION_QUOTE_ONLY 4','#define USTS_S2_SESSION_MAINTENANCE 5','#endif',
 ]
 gate_calls=feature_calls|{'UstsS2InitEntryContext','UstsS2InitEntryGateReport','UstsS2SameEntryContext','UstsS2AddGateVeto','UstsS2GateFeaturesReady','UstsS2EvaluateEntryRiskGate','UstsS2InitEntryGateCycleReport','UstsS2EntryGateCycle'}
 owner.native.check_source(gate,gate_directives,gate_calls)
 owner.native.check_source(gate_cycle,['#ifndef USTS_S2_ENTRY_GATE_CYCLE_MQH','#define USTS_S2_ENTRY_GATE_CYCLE_MQH',gate_cycle_inc,'#endif'],gate_calls)
 if gate.count(gate_inc)!=1:raise AssertionError('Gate include nonunique')
 gate=gate.replace(gate_inc,'',1)
 if gate_cycle.count(gate_cycle_inc)!=1:raise AssertionError('Gate cycle include nonunique')
 gate_cycle=gate_cycle.replace(gate_cycle_inc,'',1)
 memory=(owner.store.HERE/'memory_file_shim.hpp').read_text().replace('s.rfind("tickframe_cp_",0)!=0',
  '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0 && s.rfind("tickframe_as_",0)!=0 && s.rfind("tickframe_ac_",0)!=0 && s.rfind("tickframe_bk_",0)!=0)')
 helpers=(owner.history.HERE/'history_checks.cpp').read_text().split('void seed(',1)[0]+(owner.HERE/'archive_fixture.hpp').read_text()
 setup=helpers+(owner.HERE/'fixture_authority.hpp').read_text()+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'proof_checks.cpp').read_text().split('int main()',1)[0]
 setup+=(owner.HERE/'daily_fixture.hpp').read_text()+(owner.HERE/'protection_fixture.hpp').read_text()+(owner.HERE/'safety_fixture.hpp').read_text()
 setup+=(owner.HERE/'feed_cycle_fixture.hpp').read_text()
 combined=gate+gate_cycle
 prefix=pure+memory+adapters+fixture+source+cycle+pipeline+ingress+feed+features+market
 suffix=setup+(owner.HERE/'entry_gate_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-entry-gate-') as d:
  temp=Path(d);exe=owner.store.compile_source(prefix+combined+suffix,args.cxx,temp,'entry_gate_ok')
  output=owner.store.run(exe);print(output)
  if output!='ENTRY_GATE 84 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if combined.count(old)!=1:raise AssertionError(f'Mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(prefix+combined.replace(old,new,1)+suffix,args.cxx,temp,'entry_gate_mutant')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not cleanly caught')
   print('ENTRY_GATE mutation caught:',label)
  exe=owner.store.compile_source(prefix+combined+suffix,args.cxx,temp,'entry_gate_fresh')
  for _ in range(5):
   if owner.store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'ENTRY_GATE {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; five stateless process repeats, no live order/strategy or durability claim')
if __name__=='__main__':main()
