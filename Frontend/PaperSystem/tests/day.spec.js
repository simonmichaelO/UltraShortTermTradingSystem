import {test,expect} from '@playwright/test';
async function act(page,button){const response=page.waitForResponse(r=>/\/api\/paper\/workspace\/[a-f0-9]+\/commands$/.test(r.url())&&r.request().method()==='POST');await button.click();const r=await response;expect(r.status()).toBe(200);await expect(page.getByText('● Snapshot acknowledged',{exact:true})).toBeVisible();return (await r.json()).state;}
async function dayWorkspace(page){await page.goto('/');await expect(page.getByRole('button',{name:'Start Paper run',exact:true})).toBeEnabled();await page.getByRole('button',{name:'Experiments',exact:true}).click();await page.getByRole('combobox',{name:'Daily boundary model',exact:true}).selectOption('boundary_replay');const created=page.waitForResponse(r=>r.url().endsWith('/api/paper/workspaces')&&r.request().method()==='POST');await page.getByRole('button',{name:'New experiment',exact:true}).click();expect((await created).status()).toBe(200);await expect(page.getByRole('button',{name:'Start Paper run',exact:true})).toBeEnabled();await page.getByRole('button',{name:'Daily risk',exact:true}).click();}
test('day proof is required, midnight revokes authority, and capital facts remain segregated',async({page})=>{
 const errors=[];page.on('pageerror',e=>errors.push(e.message));await dayWorkspace(page);
 let s=await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));expect(s.accepted).toBe(0);expect(s.day_known).toBe(false);
 s=await act(page,page.getByRole('button',{name:'Advance supplied clock +60s',exact:true}));expect(s.day_known).toBe(true);expect(s.requested_mode).toBe('Off');expect(s.selected).toBe(-1);expect(s.accepted).toBe(0);
 await expect(page.getByText('Proved fixture window',{exact:true})).toHaveCount(0);await expect(page.getByRole('cell',{name:'INCOMPLETE',exact:true})).toBeVisible();
 s=await act(page,page.getByRole('button',{name:'Resume Paper +20s',exact:true}));expect(s.accepted).toBeGreaterThan(0);
 const cash=s.cash_cents,peak=s.peak_cents,profit=s.realised_cents;s=await act(page,page.getByRole('button',{name:'Report fictional deposit $10',exact:true}));
 expect(s.cash_policy_hold).toBe(true);expect(s.day_known).toBe(false);expect(s.cash_cents).toBe(cash);expect(s.peak_cents).toBe(peak);expect(s.realised_cents).toBe(profit);
 await expect(page.getByText(/Policy hold: ENTRY BLOCKED · approval required/)).toBeVisible();
 await page.screenshot({path:'test-results/day-capital-desktop.png',fullPage:true});
 const posts=[];page.on('request',r=>{if(r.method()==='POST')posts.push(r.url());});await page.reload();await expect(page.getByRole('button',{name:'Daily risk',exact:true})).toBeEnabled();await page.getByRole('button',{name:'Daily risk',exact:true}).click();await expect(page.getByText(/Policy hold: ENTRY BLOCKED · approval required/)).toBeVisible();expect(posts).toEqual([]);expect(errors).toEqual([]);
});
test('mobile clock outage across midnight does not invent baseline or overflow',async({page})=>{
 await page.setViewportSize({width:390,height:844});await dayWorkspace(page);
 await act(page,page.getByRole('button',{name:'Pause clock evidence',exact:true}));let s=await act(page,page.getByRole('button',{name:'Advance supplied clock +60s',exact:true}));expect(s.day_known).toBe(false);
 await act(page,page.getByRole('button',{name:'Resume clock evidence',exact:true}));s=await act(page,page.getByRole('button',{name:'+10s',exact:true}));expect(s.day_known).toBe(false);expect(s.broker_day_key).toBe(-1);expect(s.day_history).toEqual([]);
 await expect(page.getByText(/Usable baseline: Unverified · no entry authority/)).toBeVisible();expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(391);await page.screenshot({path:'test-results/day-clock-mobile.png',fullPage:true});
});
