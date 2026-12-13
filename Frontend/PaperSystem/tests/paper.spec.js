import {test,expect} from '@playwright/test';
async function ready(page){await page.goto('/');await expect(page.getByRole('button',{name:'Start Paper run',exact:true})).toBeEnabled();}
async function act(page,button){const response=page.waitForResponse(r=>(/\/api\/paper\/(?:evaluate|workspace\/[a-f0-9]+\/commands)$/.test(r.url()))&&r.request().method()==='POST');await button.click();const r=await response;expect(r.status()).toBe(200);await expect(page.getByText('● Snapshot acknowledged',{exact:true})).toBeVisible();return (await r.json()).state;}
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
 await page.getByRole('button',{name:'Intelligence',exact:true}).click();await expect(page.getByText('Statistical intelligence',{exact:true})).toBeVisible();
 await page.screenshot({path:'test-results/paper-intelligence.png',fullPage:true});expect(errors).toEqual([]);
});
test('unknown result survives restart and reconciles only explicitly',async({page})=>{
 await ready(page);await act(page,page.getByRole('button',{name:'Lose next simulated reply',exact:true}));
 let state=await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 expect(state.pending_id).toBe(1);expect(state.positions).toHaveLength(0);
 state=await act(page,page.getByRole('button',{name:'↻ Restart',exact:true}));expect(state.pending_id).toBe(1);
 await expect(page.getByRole('button',{name:'Reconcile as never sent',exact:true})).toBeDisabled();
 await page.getByRole('button',{name:'Execution',exact:true}).click();
 state=await act(page,page.getByRole('button',{name:'Observe fiction #1',exact:true}));expect(state.pending_id).toBe(0);expect(state.requested_mode).toBe('Off');expect(state.reserved_risk_cents).toBeGreaterThan(0);
 state=await act(page,page.getByRole('button',{name:'+1s',exact:true}));expect(state.execution_orders[0].state).toBe(5);expect(state.reserved_risk_cents).toBe(0);
});
test('saved experiment reopens by verified native replay',async({page})=>{
 await ready(page);await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 await page.getByRole('button',{name:'Experiments',exact:true}).click();
 await page.getByRole('button',{name:'Save current experiment',exact:true}).click();
 await expect(page.getByRole('status')).toContainText('saved and hashed');
 await page.getByRole('button',{name:'Verified replay ↗',exact:true}).first().click();
 await expect(page.getByText(/Saved inputs replayed through the same kernel/)).toContainText('result hash verified');
 await expect(page.getByRole('heading',{name:'Your Paper command centre'})).toBeVisible();
});
test('mobile selection and visible safe controls, no document overflow',async({page})=>{
 await page.setViewportSize({width:390,height:844});await ready(page);
 const response=page.waitForResponse(r=>(/\/api\/paper\/(?:evaluate|workspace\/[a-f0-9]+\/commands)$/.test(r.url())));
 await page.getByLabel('Entry instrument',{exact:true}).selectOption('8');expect((await (await response).json()).state.selected).toBe(8);
 await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 await expect(page.getByRole('button',{name:'↻ Restart',exact:true})).toBeVisible();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(391);
 await page.screenshot({path:'test-results/paper-mobile.png',fullPage:true});
});
test('service failure never fabricates success or replaces last snapshot',async({page})=>{
 await ready(page);await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 await page.route('**/api/paper/workspace/*/commands',route=>route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Injected outage'})}));
 await page.getByRole('button',{name:'↻ Restart',exact:true}).click();
 await expect(page.getByRole('alert')).toContainText('Last returned snapshot retained');
 await expect(page.getByRole('button',{name:'Paper',exact:true})).toHaveAttribute('aria-pressed','true');
});

test('browser reload retains native exposure without issuing a new command',async({page})=>{
 await ready(page);const prior=await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 const posts=[];page.on('request',r=>{if(r.method()==='POST')posts.push(r.url());});
 await page.reload();await expect(page.getByText('Durable synthetic workspace',{exact:true})).toBeVisible();
 await expect(page.getByRole('button',{name:'Paper',exact:true})).toHaveAttribute('aria-pressed','true');
 const id=await page.evaluate(()=>localStorage.getItem('tickframe.paper.workspace.v1'));
 const current=await (await page.request.get(`/api/paper/workspace/${id}`)).json();
 expect(current.state.positions).toEqual(prior.positions);expect(current.state.accepted).toBe(prior.accepted);expect(posts).toEqual([]);
});
test('committed command with lost reply retries exact key and does not duplicate',async({page})=>{
 await ready(page);let firstBody;
 await page.route('**/api/paper/workspace/*/commands',async route=>{firstBody=route.request().postDataJSON();const response=await route.fetch();expect(response.status()).toBe(200);await route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Reply lost after commit'})});},{times:1});
 await page.getByRole('button',{name:'Start Paper run',exact:true}).click();
 await expect(page.getByRole('button',{name:'Retry exact request',exact:true})).toBeVisible();
 await expect(page.getByRole('button',{name:'+10s',exact:true})).toBeDisabled();
 const response=page.waitForResponse(r=>r.url().endsWith('/commands')&&r.status()===200);
 await page.getByRole('button',{name:'Retry exact request',exact:true}).click();
 const recovered=await response;expect(recovered.request().postDataJSON()).toEqual(firstBody);
 const result=await recovered.json();expect(result.receipt.duplicate).toBe(true);expect(result.workspace.revision).toBe(1);
 await expect(page.getByRole('button',{name:'+10s',exact:true})).toBeEnabled();
 await expect(page.getByRole('button',{name:'Retry exact request',exact:true})).toHaveCount(0);
});
test('stale tab cannot overwrite workspace and archive inspection stays read-only',async({page,context})=>{
 await ready(page);await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 const other=await context.newPage();await other.goto('/');await expect(other.getByRole('button',{name:'+10s',exact:true})).toBeEnabled();
 await act(page,page.getByRole('button',{name:'+10s',exact:true}));
 await other.getByRole('button',{name:'+60s',exact:true}).click();
 await expect(other.getByRole('alert')).toContainText('Stale workspace revision');
 await other.getByRole('button',{name:'Refresh durable workspace',exact:true}).click();
 await expect(other.getByRole('button',{name:'+10s',exact:true})).toBeEnabled();
 await page.getByRole('button',{name:'Experiments',exact:true}).click();
 await page.getByRole('button',{name:'Save current experiment',exact:true}).click();
 await expect(page.getByRole('status')).toContainText('saved and hashed');
 await page.getByRole('button',{name:'Verified replay ↗',exact:true}).first().click();
 await expect(page.getByRole('button',{name:'+10s',exact:true})).toBeDisabled();
 await page.getByRole('button',{name:'Return to active workspace',exact:true}).click();
 await expect(page.getByRole('button',{name:'+10s',exact:true})).toBeEnabled();
 await other.close();
});
test('reload after lost reply reads committed state but never automatically resends entry',async({page})=>{
 await ready(page);
 await page.route('**/api/paper/workspace/*/commands',async route=>{await route.fetch();await route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Lost acknowledgement'})});},{times:1});
 await page.getByRole('button',{name:'Start Paper run',exact:true}).click();
 await expect(page.getByRole('button',{name:'Retry exact request',exact:true})).toBeVisible();
 const posts=[];page.on('request',r=>{if(r.method()==='POST')posts.push(r.url());});
 await page.reload();
 await expect(page.getByRole('button',{name:'Retry exact request',exact:true})).toBeVisible();
 await expect(page.getByRole('button',{name:'+10s',exact:true})).toBeDisabled();
 expect(posts).toEqual([]);
 await page.getByRole('button',{name:'Refresh durable workspace',exact:true}).click();
 await expect(page.getByRole('button',{name:'+10s',exact:true})).toBeEnabled();
 expect(posts).toEqual([]);
});
test('separate dataset retains old workspace and exports verified journal',async({page})=>{
 await ready(page);const prior=await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 const identity=await page.evaluate(()=>localStorage.getItem('tickframe.paper.workspace.v1'));
 await page.getByRole('button',{name:'Experiments',exact:true}).click();
 page.once('dialog',d=>d.accept());
 await page.getByRole('button',{name:'New experiment',exact:true}).click();
 await expect(page.getByRole('button',{name:'Off',exact:true})).toHaveAttribute('aria-pressed','true');
 const newId=await page.evaluate(()=>localStorage.getItem('tickframe.paper.workspace.v1'));expect(newId).not.toBe(identity);
 const row=page.locator('.archive-row').filter({hasText:`Workspace ${identity.slice(0,8)}`});
 await row.getByRole('button',{name:'Open workspace',exact:true}).click();
 await expect(page.getByRole('button',{name:'Paper',exact:true})).toHaveAttribute('aria-pressed','true');
 const current=await (await page.request.get(`/api/paper/workspace/${identity}`)).json();expect(current.state.positions).toEqual(prior.positions);
 const download=page.waitForEvent('download');await page.getByRole('button',{name:'Export command journal',exact:true}).click();
 expect((await download).suggestedFilename()).toBe('tickframe-synthetic-command-journal.json');
});

test('native multi-engine panels use closed frames and never invent probability',async({page})=>{
 await ready(page);const first=await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 expect(first.decision_profile).toBe('multiframe_research');expect(first.win_probability).toBeNull();expect(first.history_source).toBe('supplied_fiction_24h_M1_fixture');
 const insight=first.decision_instruments[0];expect(insight.frames.every(f=>f.closed>=6)).toBe(true);
 await page.getByRole('button',{name:'Intelligence',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Closed-frame hierarchy',exact:true})).toBeVisible();
 await expect(page.locator('.engine-grid .panel')).toHaveCount(8);
 await expect(page.getByRole('heading',{name:'Attributed synthetic strategy outcomes',exact:true})).toBeVisible();
 const after=await act(page,page.getByRole('button',{name:'+60s',exact:true}));
 expect(after.decision_instruments[0].frames[0].last_end_msc).toBeGreaterThan(insight.frames[0].last_end_msc);
 expect(after.decision_instruments[0].structure_high).toBe(insight.structure_high);
 expect(after.decision_instruments[0].strategy_outcomes.reduce((n,v)=>n+v.samples,0)).toBe(after.trades.length);
 await page.screenshot({path:'test-results/paper-native-engines.png',fullPage:true});
});

test('unavailable earlier workspace offers explicit separate dataset without silently resetting history',async({page})=>{
 await ready(page);await act(page,page.getByRole('button',{name:'Start Paper run',exact:true}));
 const old=await page.evaluate(()=>localStorage.getItem('tickframe.paper.workspace.v1'));
 await page.route(`**/api/paper/workspace/${old}`,route=>route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Paper workspace frozen: source mismatch'})}),{times:1});
 await page.reload();await expect(page.getByRole('alert')).toContainText('source mismatch');
 expect(await page.evaluate(()=>localStorage.getItem('tickframe.paper.workspace.v1'))).toBe(old);
 page.once('dialog',d=>d.accept());await page.getByRole('button',{name:'Start separate research dataset',exact:true}).click();
 await expect(page.getByRole('button',{name:'Off',exact:true})).toHaveAttribute('aria-pressed','true');
 expect(await page.evaluate(()=>localStorage.getItem('tickframe.paper.workspace.v1'))).not.toBe(old);
 const prior=await (await page.request.get(`/api/paper/workspace/${old}`)).json();expect(prior.state.positions.length).toBeGreaterThan(0);
 expect(await page.evaluate(()=>JSON.parse(localStorage.getItem('tickframe.paper.held-references.v1'))[0].id)).toBe(old);
});


test('execution requests partial fills and cancellation use actual native lifecycle',async({page})=>{
 await ready(page);await page.getByRole('button',{name:'Execution',exact:true}).click();
 await act(page,page.getByRole('button',{name:'Next fill in two parts',exact:true}));await act(page,page.getByRole('button',{name:'Hold fictional venue',exact:true}));
 await act(page,page.locator('.watch button').nth(0));await act(page,page.getByRole('button',{name:'Paper',exact:true}));
 let s=await act(page,page.getByRole('button',{name:'+10s',exact:true}));expect(s.execution_orders[0].state).toBe(0);expect(s.positions).toHaveLength(0);expect(s.execution_orders[0].effective_trigger).toBeNull();
 await act(page,page.getByRole('button',{name:'Release fictional venue',exact:true}));s=await act(page,page.getByRole('button',{name:'+1s',exact:true}));
 expect(s.execution_orders[0].state).toBe(2);expect(s.execution_fills).toHaveLength(1);expect(s.reserved_slots).toBe(1);
 await page.screenshot({path:'test-results/paper-execution-partial.png',fullPage:true});
 const risk=s.reserved_risk_cents;s=await act(page,page.getByRole('button',{name:'Cancel #1',exact:true}));expect(s.reserved_risk_cents).toBe(risk);
 await act(page,page.getByRole('button',{name:'Off',exact:true}));s=await act(page,page.getByRole('button',{name:'+1s',exact:true}));expect(s.execution_orders[0].state).toBe(5);expect(s.reserved_risk_cents).toBe(0);expect(s.positions).toHaveLength(1);
 await expect(page.getByRole('heading',{name:'Supplied fill facts',exact:true})).toBeVisible();
});
test('mobile execution shows request versus observed amendments without overflow',async({page})=>{
 await page.setViewportSize({width:390,height:844});await ready(page);await page.getByRole('button',{name:'Execution',exact:true}).click();
 await act(page,page.getByRole('button',{name:'Hold fictional venue',exact:true}));await page.getByLabel('Entry instrument',{exact:true}).selectOption('0');
 await expect(page.getByText('● Snapshot acknowledged',{exact:true})).toBeVisible();
 await act(page,page.getByRole('button',{name:'Paper',exact:true}));await act(page,page.getByRole('button',{name:'+10s',exact:true}));
 await act(page,page.getByRole('button',{name:'Observe fiction #1',exact:true}));let s=await act(page,page.getByRole('button',{name:'Improve trigger #1',exact:true}));
 const price=s.execution_orders[0].effective_trigger;expect(s.execution_operations.at(-1).state).toBe(0);
 s=await act(page,page.getByRole('button',{name:'Observe fiction #1',exact:true}));expect(s.execution_orders[0].effective_trigger).toBe(price-1);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(391);
 await page.screenshot({path:'test-results/paper-execution-mobile.png',fullPage:true});
});
