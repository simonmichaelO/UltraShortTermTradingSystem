// Operator session stays in an HttpOnly cookie. CSRF and challenge state are memory-only.
// No automatic retry of login, verification, rearming or retained workspace requests.
export class PaperTransport {
 constructor(fetcher=(...args)=>fetch(...args)){this.fetcher=fetcher;this.csrf=null;this.onRequired=null;}
 setCsrf(value){if(value!==null&&!/^[a-f0-9]{64}$/.test(value))throw Error('Invalid access response; controls remain locked');this.csrf=value;}
 async request(path,body){
  const options={credentials:'same-origin',redirect:'error'};
  if(body!==undefined){options.method='POST';options.headers={'Content-Type':'application/json',...(this.csrf?{'X-Paper-CSRF':this.csrf}:{})};options.body=JSON.stringify(body);}
  const response=await this.fetcher(`/api/paper/${path}`,options);
  const data=await response.json();
  if(!response.ok){
   if(!path.startsWith('access/')&&(response.status===401||response.status===428))this.onRequired?.(response.status);
   const error=Error(data.detail||'Paper service unavailable');error.status=response.status;if(['workspace','archive'].includes(data.storage_fault))error.storageFault=data.storage_fault;throw error;
  }
  return data;
 }
}
export const paperTransport=new PaperTransport();
export const paperApi=(path,body)=>paperTransport.request(path,body);
