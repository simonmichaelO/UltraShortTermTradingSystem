import {test,expect} from '@playwright/test';
async function ready(page){await page.goto('/');await expect(page.getByRole('button',{name:'Start Paper run',exact:true})).toBeEnabled();}
async function act(page,button){const response=page.waitForResponse(r=>r.url().endsWith('/api/paper/evaluate')&&r.request().method()==='POST');await button.click();const r=await response;expect(r.status()).toBe(200);await expect(page.getByText('● Snapshot acknowledged',{exact:true})).toBeVisible();return (await r.json()).state;}
test('native decisions, exposure, switch, Off protection and restart in real UI',async({page})=>{
 const errors=[];page.on('pageerror',e=>errors.push(e.message));await ready(page);
 await expect(page.getByText('ORDER CAPABILITY: NONE')).toBeVisible();
 let state=await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 expect(state.accepted).toBeGreaterThan(0);expect(state.positions.length).toBeGreaterThan(0);
 await expect(page.getByRole('button',{name:'Paper',exact:true})).toHaveAttribute('aria-pressed','true');
 const prior=state.accepted;
 await act(page,page.getByRole('button',{name:'Off',exact:true}));
 await act(page,page.locator('.watch button').nth(1));
 state=await act(page,page.getByRole('button',{name:'+60s',exact:true}));
 expect(state.accepted).toBe(prior);expect(state.trades.length).toBeGreaterThan(2);expect(state.selected).toBe(1);
 state=await act(page,page.getByRole('button',{name:'↻ Restart',exact:true}));
 expect(state.requested_mode).toBe('Off');expect(state.selected).toBe(-1);expect(state.context).toBe(2);
 await page.getByRole('button',{name:'Intelligence',exact:true}).click();await expect(page.getByText('Statistical deviation',{exact:true})).toBeVisible();
 await page.screenshot({path:'test-results/paper-intelligence.png',fullPage:true});expect(errors).toEqual([]);
});
test('unknown result survives restart and reconciles only explicitly',async({page})=>{
 await ready(page);await act(page,page.getByRole('button',{name:'Lose next simulated reply',exact:true}));
 let state=await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 expect(state.pending_id).toBe(1);expect(state.positions).toHaveLength(0);
 state=await act(page,page.getByRole('button',{name:'↻ Restart',exact:true}));expect(state.pending_id).toBe(1);
 state=await act(page,page.getByRole('button',{name:'Reconcile as never sent',exact:true}));expect(state.pending_id).toBe(0);
 await page.getByRole('button',{name:'Journal',exact:true}).click();await expect(page.getByRole('cell',{name:'Never sent · synthetic evidence',exact:true})).toBeVisible();
});
test('saved experiment reopens by verified native replay',async({page})=>{
 await ready(page);await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 await page.getByRole('button',{name:'Experiments',exact:true}).click();
 await page.getByRole('button',{name:'Save current experiment',exact:true}).click();
 await expect(page.getByRole('status')).toContainText('saved and hashed');
 await page.getByRole('button',{name:'Verified replay ↗',exact:true}).first().click();
 await expect(page.getByRole('status')).toContainText('result hash verified');
 await expect(page.getByRole('heading',{name:'Your Paper command centre'})).toBeVisible();
});
test('mobile selection and visible safe controls, no document overflow',async({page})=>{
 await page.setViewportSize({width:390,height:844});await ready(page);
 const response=page.waitForResponse(r=>r.url().endsWith('/api/paper/evaluate'));
 await page.getByLabel('Entry instrument',{exact:true}).selectOption('8');expect((await (await response).json()).state.selected).toBe(8);
 await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 await expect(page.getByRole('button',{name:'↻ Restart',exact:true})).toBeVisible();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(391);
 await page.screenshot({path:'test-results/paper-mobile.png',fullPage:true});
});
test('service failure never fabricates success or replaces last snapshot',async({page})=>{
 await ready(page);await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 await page.route('**/api/paper/evaluate',route=>route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Injected outage'})}));
 await page.getByRole('button',{name:'↻ Restart',exact:true}).click();
 await expect(page.getByRole('alert')).toContainText('Last returned snapshot retained');
 await expect(page.getByRole('button',{name:'Paper',exact:true})).toHaveAttribute('aria-pressed','true');
});
