import React,{useEffect,useState} from 'react';
import {paperApi} from './access-client.js';
import {validateStorage} from './storage-status.js';
export function StorageHealth({onWorkspaceBlocked,workspaceBlocked=false}){
 const [value,V]=useState(null),[busy,B]=useState(false),[error,E]=useState('');
 async function check(){B(true);E('');try{const data=validateStorage(await paperApi('storage'));V(data);onWorkspaceBlocked(data.workspace.status==='frozen');}catch(e){E(e.message);onWorkspaceBlocked(true);}finally{B(false);}}
 useEffect(()=>{check();},[]);
 const failed=workspaceBlocked||!!error||value?.workspace.status==='frozen'||value?.archive.status==='frozen';
 return <details className={`storage-health ${failed?'storage-frozen':''}`} open={failed||undefined}>
  <summary>Storage continuity · {failed?'FROZEN / UNAVAILABLE':value?'file checks complete':'checking'}</summary>
  <p>Local supplied-fiction file, schema and registry checks. Not a backup, full dataset replay or authenticated anti-rollback proof.</p>
  {error&&<p role="alert">Status unavailable: {error}</p>}
  {value&&<dl>{['workspace','archive'].map(name=><React.Fragment key={name}><dt>{name==='workspace'?'Active workspace store':'Saved experiment archive'}</dt><dd>{value[name].status.toUpperCase()}{value[name].status==='verified'&&` · ${value[name].records} records · ${value[name].frozen_datasets} frozen datasets`}</dd></React.Fragment>)}</dl>}
  {failed&&<p>Commands cannot repair missing or replaced storage. No blank dataset is created and no retained request is resent. A storage fault does not prove that an earlier request never committed.</p>}
  <button disabled={busy} onClick={check}>Check storage continuity</button>
  <small>Read-only check. Does not reset, repair, restore, retry commands or enable Paper.</small>
 </details>;
}
