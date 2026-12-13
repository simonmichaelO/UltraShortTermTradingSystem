import {test,expect} from '@playwright/test';
test('actual file loss blocks writes, retains exact pending bytes, and never auto resets or resends',async({page})=>{
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto('/');await expect(page.getByRole('button',{name:'Start Paper run',exact:true})).toBeEnabled();
 await page.getByText('Storage continuity · file checks complete',{exact:true}).click();
 await page.getByRole('button',{name:'Check storage continuity',exact:true}).click();
 await expect(page.getByText('VERIFIED · 1 records · 0 frozen datasets',{exact:true})).toBeVisible();
 // Archive failure is independent: native workspace commands remain usable.
 expect((await page.request.post('/__test/storage',{headers:{Origin:'http://127.0.0.1:5195'},data:{store:'archive',operation:'remove'}})).status()).toBe(200);
 await page.getByRole('button',{name:'Check storage continuity',exact:true}).click();
 await expect(page.getByText('Storage continuity · FROZEN / UNAVAILABLE',{exact:true})).toBeVisible();
 await expect(page.getByRole('button',{name:'Start Paper run',exact:true})).toBeEnabled();
 const started=page.waitForResponse(r=>r.url().endsWith('/commands')&&r.request().method()==='POST');
 await page.getByRole('button',{name:'Start Paper run',exact:true}).click();expect((await started).status()).toBe(200);
 await expect(page.getByRole('button',{name:'Resume Paper +20s',exact:true})).toBeEnabled();
 // Lose the real workspace immediately before an entry-bearing request.
 expect((await page.request.post('/__test/storage',{headers:{Origin:'http://127.0.0.1:5195'},data:{store:'workspace',operation:'remove'}})).status()).toBe(200);
 const refused=page.waitForResponse(r=>r.url().endsWith('/commands')&&r.request().method()==='POST');
 await page.getByRole('button',{name:'Resume Paper +20s',exact:true}).click();const response=await refused;expect(response.status()).toBe(503);
 const sent=response.request().postDataJSON();
 const retained=await page.evaluate(()=>localStorage.getItem('tickframe.paper.pending.v1'));
 expect(JSON.parse(retained).body).toEqual(sent);
 await expect(page.getByRole('button',{name:'Resume Paper +20s',exact:true})).toBeDisabled();
 await page.getByRole('button',{name:'Check storage continuity',exact:true}).click();
 await expect(page.getByText('FROZEN',{exact:true})).toHaveCount(2);
 await page.screenshot({path:'test-results/storage-frozen-desktop.png',fullPage:true});
 // Putting the same files back is not a repair/automatic fresh-start permission.
 for(const store of ['workspace','archive'])expect((await page.request.post('/__test/storage',{headers:{Origin:'http://127.0.0.1:5195'},data:{store,operation:'restore'}})).status()).toBe(200);
 const posts=[];page.on('request',r=>{if(r.method()==='POST'&&r.url().includes('/api/paper/'))posts.push(r.url());});
 await page.setViewportSize({width:390,height:844});await page.reload();
 await expect(page.getByText('Storage continuity · FROZEN / UNAVAILABLE',{exact:true})).toBeVisible();
 await expect(page.getByRole('button',{name:'Start separate research dataset',exact:true})).toBeDisabled();
 expect(await page.evaluate(()=>localStorage.getItem('tickframe.paper.pending.v1'))).toBe(retained);
 expect(posts).toEqual([]);expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(391);
 await page.screenshot({path:'test-results/storage-frozen-mobile.png',fullPage:true});
 const retried=page.waitForResponse(r=>r.url().endsWith('/commands')&&r.request().method()==='POST');
 await page.getByRole('button',{name:'Retry exact request',exact:true}).click();const retry=await retried;
 expect(retry.status()).toBe(503);expect(retry.request().postDataJSON()).toEqual(sent);
 expect(await page.evaluate(()=>localStorage.getItem('tickframe.paper.pending.v1'))).toBe(retained);
 expect(errors).toEqual([]);
});
