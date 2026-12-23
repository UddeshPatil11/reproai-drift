// Run against the real local dashboard. Starts one actual investigation.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { readFile, mkdir } from 'node:fs/promises'
import { createHash } from 'node:crypto'

const browser = await chromium.launch({channel:'chrome', headless:true})
try {
  const page = await browser.newPage({viewport:{width:1440,height:960}})
  const errors = []
  page.on('pageerror',error=>errors.push(error.message))
  page.on('console',msg=>{if(msg.type()==='error')console.error(msg.text())})
  const click = name => page.getByRole('button',{name,exact:true}).first().click()
  await mkdir('../artifacts',{recursive:true})
  await page.goto('http://127.0.0.1:8765')
  await page.getByText('API connected').waitFor()
  await page.locator('nav').getByText('New Investigation').click()
  await click('Start investigation')
  await page.getByText('Running isolated trials',{exact:false}).waitFor()
  const terminal = page.locator('.heading .badge:not(.RUNNING)')
  await terminal.waitFor({timeout:180000})
  assert.equal(await terminal.textContent(),'complete')
  await page.screenshot({path:'../artifacts/desktop.png', fullPage:true})
  assert.equal(await page.locator('.repair').count(),3)
  await page.locator('.rejected').click()
  await page.getByText('captured once failed').first().waitFor()
  const pending = page.waitForEvent('download')
  await click('Export BugDNA')
  const file = await pending
  const bundle = JSON.parse(await readFile(await file.path(),'utf8'))
  const record = bundle.investigation
  const ordered = (_,v)=>v && typeof v==='object'&&!Array.isArray(v)
      ? Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v
  assert.equal(createHash('sha256').update(JSON.stringify(record,ordered)).digest('hex'),bundle.investigation_sha256)
  assert.equal(record.state,'COMPLETE')
  assert.equal(new Set(record.trials.map(t=>t.id)).size,16)
  assert.deepEqual(record.result.repairs_from_f.map(r=>r.mask),[1,2])
  assert.equal(record.result.rows.find(r=>r.mask===4).verdict,'REJECTED')
  await file.saveAs('../artifacts/'+file.suggestedFilename())
  for(const section of ['DriftScan','CausalLab','Repair Frontier','BugDNA','History']) {
    await page.locator('nav').getByText(section).click()
    await page.getByRole('heading',{name:section==='History'?'Investigation history':section,level:1}).waitFor()
  }
  await page.locator('.history').filter({hasText:record.id.slice(0,8)}).click()
  await page.reload()
  await page.getByText('#'+record.id.slice(0,8)).waitFor()
  await page.setViewportSize({width:390,height:844})
  await page.screenshot({path:'../artifacts/mobile.png',fullPage:true})
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),390)
  await click('Toggle navigation')
  await click('History')
  await page.locator('.history').first().waitFor()
  assert.deepEqual(errors,[])
  console.log(record.id,record.state,record.trials.length,'trials, verified download, history and mobile layout')
} finally {
  await browser.close()
}
