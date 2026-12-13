// Only synthetic workspace identity and pending command are stored in the browser.
// No automatic resend of an entry request on page load or after an error.
const ID=/^[a-f0-9]{32}$/;
export const WORKSPACE_KEY='tickframe.paper.workspace.v1';
export const PENDING_KEY='tickframe.paper.pending.v1';
export const HELD_KEY='tickframe.paper.held-references.v1';
export class WorkspaceClient {
 constructor(api,storage,keygen=()=>crypto.randomUUID().replaceAll('-','')){this.api=api;this.storage=storage;this.keygen=keygen;this.current=null;this.pending=null;}
 load(){
  const saved=this.storage.getItem(WORKSPACE_KEY),raw=this.storage.getItem(PENDING_KEY);
  if(saved&&!ID.test(saved))throw Error('Stored synthetic workspace identity is invalid; no commands sent');
  if(raw){
   try{this.pending=JSON.parse(raw);}catch{throw Error('Stored request is invalid; no commands sent');}
   const p=this.pending;
   if(!p||!['create','command'].includes(p.kind)||!p.body||!ID.test(p.body.request_id)||(p.kind==='command'&&!ID.test(p.id)))throw Error('Stored request is invalid; no commands sent');
   if(p.kind==='command'&&saved!==p.id)throw Error('Stored request belongs to a different workspace; no commands sent');
  }
  return saved;
 }
 remember(result){
  if(!result.workspace||!ID.test(result.workspace.id)||result.state.order_capability!==false||result.state.broker_connected!==false||!result.workspace.replay_verified)throw Error('Durable non-sending workspace contract failed');
  this.storage.setItem(WORKSPACE_KEY,result.workspace.id);
  this.current=result;
  return result;
 }
 clear(){this.storage.removeItem(PENDING_KEY);this.pending=null;}
 async boot(fresh){
  const saved=this.load();
  if(this.pending?.kind==='create')return this.retry(); // Empty Off-only creation, never an entry command.
  if(saved)return this.remember(await this.api(`workspace/${saved}`));
  return this.create(fresh);
 }
 async separate(fresh){
  // Explicit UI-confirmed fork after an unavailable/incompatible workspace. Never
  // delete server history or automatically resend an old pending entry request.
  const reference={id:this.storage.getItem(WORKSPACE_KEY),pending:this.storage.getItem(PENDING_KEY)};
  const raw=this.storage.getItem(HELD_KEY),held=raw?JSON.parse(raw):[];
  if(!Array.isArray(held))throw Error('Held workspace references are invalid; nothing changed');
  if(!held.some(v=>JSON.stringify(v)===JSON.stringify(reference))){
   if(held.length>=16)throw Error('Held workspace reference capacity reached; nothing overwritten');
   held.push(reference);this.storage.setItem(HELD_KEY,JSON.stringify(held));
  }
  this.clear();return this.create(fresh);
 }
 async create(fresh){
  if(this.pending)throw Error('Reconcile the unacknowledged request before creating a different workspace');
  const {scenario,seed,initial_cents}=fresh;
  this.pending={kind:'create',body:{request_id:this.keygen(),scenario,seed,initial_cents,...(fresh.decision_profile?{decision_profile:fresh.decision_profile}:{}),...(fresh.execution_profile?{execution_profile:fresh.execution_profile}:{}),...(fresh.day_profile?{day_profile:fresh.day_profile}:{})}};
  return this.send();
 }
 async apply(actions){
  if(this.pending)throw Error('An unacknowledged request is retained; retry that exact request or refresh first');
  if(!this.current)throw Error('No acknowledged durable workspace');
  this.pending={kind:'command',id:this.current.workspace.id,body:{request_id:this.keygen(),expected_revision:this.current.workspace.revision,actions}};
  return this.send();
 }
 async send(){
  // Persist the exact key and payload BEFORE any POST. If storage fails, send nothing.
  this.storage.setItem(PENDING_KEY,JSON.stringify(this.pending));
  const p=this.pending,path=p.kind==='create'?'workspaces':`workspace/${p.id}/commands`;
  const result=this.remember(await this.api(path,p.body));
  this.clear();return result;
 }
 async retry(){if(!this.pending)throw Error('No unacknowledged request');return this.send();}
 async refresh(id=this.current?.workspace.id){
  if(!id||!ID.test(id))throw Error('No workspace identity to refresh');
  const result=this.remember(await this.api(`workspace/${id}`));
  // A new command uses the newly read revision: an older in-flight command cannot
  // also commit against it. Refresh is a read, not proof of never-sent evidence.
  this.clear();return result;
 }
}
