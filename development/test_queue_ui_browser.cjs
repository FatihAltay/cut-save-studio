// Run against Vite with PLAYWRIGHT_MODULE pointing to an installed Playwright.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const base=process.env.QUEUE_UI_URL||'http://127.0.0.1:5186';
const out=process.env.QUEUE_UI_EVIDENCE||'web/client/test-results/queue';
(async()=>{
 fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:900}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  const visit=async(lang='tr',theme='dark')=>{await page.goto(`${base}/test-fixtures/queue.html?lang=${lang}&theme=${theme}`);await page.locator('.queue-row').first().waitFor();};
  await visit();
  const locales=await page.evaluate(async()=>{const {queueLocales,queueCopy}=await import('/src/queue_copy.ts');const {languages}=await import('/src/languages.ts');return {queueLocales,supported:languages.map(x=>x.code),rows:queueLocales.map(lang=>queueCopy(lang))};});
  assert.deepEqual(locales.queueLocales.slice().sort(),locales.supported.slice().sort());
  for(const row of locales.rows){assert.equal(Object.keys(row).length,25);assert(Object.values(row).every(value=>typeof value==='string'&&value.trim().length>0));}
  let combinations=0;
  for(const lang of locales.queueLocales)for(const theme of ['light','dark'])for(const width of [320,390,1280]){
   await page.setViewportSize({width,height:900});await visit(lang,theme);
   const layout=await page.evaluate(()=>{
    const rows=[...document.querySelectorAll('.queue-row')],buttons=[...document.querySelectorAll('.queue-action')];
    return {overflow:document.documentElement.scrollWidth>innerWidth,columns:rows.map(x=>x.querySelector('.queue-actions').getBoundingClientRect().right),buttons:buttons.map(x=>({width:x.getBoundingClientRect().width,height:x.getBoundingClientRect().height,label:x.getAttribute('aria-label'),title:x.title})),names:rows.map(x=>x.querySelector('.queue-state').textContent)};
   });
   assert(!layout.overflow,`${lang}/${theme}/${width}: overflow`);
   assert(layout.columns.every(x=>Math.abs(x-layout.columns[0])<1),'actions aligned');
   assert(layout.buttons.every(x=>x.width>=44&&x.height>=44&&x.label&&x.title),'accessible touch targets');
   assert(layout.names.every(x=>x&&!['missing','resumed','damaged','running','waiting'].includes(x)),'human status');
   if(['tr','ar'].includes(lang)&&[390,1280].includes(width))await page.screenshot({path:`${out}/after-${lang}-${theme}-${width}.png`,fullPage:true});
   combinations++;
  }
  await page.setViewportSize({width:1280,height:900});await visit();
  assert.equal(await page.locator('.queue-row').count(),11);
  assert.equal(await page.locator('.queue-row code').count(),0);
  assert.equal(await page.locator('.queue-row a').getAttribute('href'),'/api/jobs/'+String(2).padStart(32,'a')+'/result');
  await page.keyboard.press('Tab');
  assert.equal(await page.evaluate(()=>getComputedStyle(document.activeElement).outlineStyle),'solid');
  assert.equal(await page.evaluate(()=>getComputedStyle(document.activeElement).outlineWidth),'2px');
  await page.screenshot({path:`${out}/keyboard-focus.png`,fullPage:false});
  const first=page.locator('.queue-row').first();
  await first.locator('button').focus();await page.keyboard.press('Enter');
  await page.waitForFunction(()=>document.querySelectorAll('.queue-row').length===10);
  await page.waitForFunction(()=>document.activeElement?.closest('.queue-row')?.getAttribute('data-queue-id')===String(1).padStart(32,'a'));
  assert.deepEqual(await page.evaluate(()=>window.calls.filter(x=>x.method==='DELETE')), [{path:'queue/'+String(0).padStart(32,'a'),method:'DELETE'}]);
  const waiting=page.locator(`[data-queue-id="${String(3).padStart(32,'a')}"]`);
  await page.evaluate(()=>window.fail=true);await waiting.locator('button').first().click();
  await page.getByRole('alert').waitFor();
  assert((await page.getByRole('alert').innerText()).includes('Yeniden'));
  assert.equal(await page.locator('button:disabled').count(),0);
  await page.evaluate(()=>window.fail=false);await waiting.locator('button').first().click();
  await page.waitForFunction(()=>!document.querySelector('[role=alert]')&&document.querySelector('[data-queue-id="'+String(3).padStart(32,'a')+'"] .queue-state')?.textContent==='Yeni bir iş olarak başlatıldı');
  await page.locator(`[data-queue-id="${String(4).padStart(32,'a')}"] button`).click();
  await page.waitForFunction(()=>document.querySelector('[data-queue-id="'+String(4).padStart(32,'a')+'"] .queue-state')?.textContent==='Duraklatıldı');
  await page.locator('summary').click();
  assert.equal(await page.locator('.queue-details code:visible').count(),10);
  await page.setViewportSize({width:320,height:900});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  // A poll started before deletion must never resurrect the removed record.
  await visit();await page.evaluate(()=>window.holdPoll=true);
  await page.waitForFunction(()=>!!window.releasePoll);
  await page.locator('.queue-row').first().locator('button').click();
  await page.waitForFunction(()=>document.querySelectorAll('.queue-row').length===10);
  await page.evaluate(()=>window.releasePoll());await page.waitForTimeout(100);
  assert.equal(await page.locator('.queue-row').count(),10);
  await page.evaluate(()=>window.failPoll=true);await page.getByRole('alert').waitFor();
  await page.evaluate(()=>window.failPoll=false);await page.waitForFunction(()=>!document.querySelector('[role=alert]'));
  await page.evaluate(()=>window.clear());await page.locator('.queue-empty').waitFor();
  const mobile=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2});
  await mobile.goto(`${base}/test-fixtures/queue.html?lang=tr&theme=light`);
  await mobile.locator('.queue-row').first().locator('button').tap();
  await mobile.waitForFunction(()=>document.querySelectorAll('.queue-row').length===10);await mobile.close();
  assert.deepEqual(errors,[]);
  fs.writeFileSync(`${out}/results.json`,JSON.stringify({combinations,locales:locales.queueLocales.length,checks:['aligned right action column','44px targets','accessible names and tooltips','keyboard focus and deletion recovery','localized states','delete record only','restart error/retry','pause','download route','details','no overflow'],pageErrors:errors},null,2));
  console.log(`PASS ${combinations} locale/theme/viewport combinations; queue actions and keyboard checks`);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
