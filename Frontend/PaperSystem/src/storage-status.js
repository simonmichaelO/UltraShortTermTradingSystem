const states=new Set(['verified','frozen','disabled']);
export function validateStorage(value){
 if(value?.scope!=='local_supplied_fiction'||value.order_capability!==false)throw Error('Storage status contract failed');
 for(const name of ['workspace','archive']){
  const row=value[name];
  if(!row||!states.has(row.status))throw Error('Storage status contract failed');
  if(row.status==='verified'&&(!Number.isInteger(row.records)||row.records<0||row.records>(name==='workspace'?16:32)||!Number.isInteger(row.frozen_datasets)||row.frozen_datasets<0||row.frozen_datasets>row.records))throw Error('Storage status contract failed');
 }
 return value;
}
