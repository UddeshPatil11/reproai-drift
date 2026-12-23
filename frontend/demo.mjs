// The launcher owns an isolated origin and evidence directory.
import {chromium} from 'playwright-core'
import {join} from 'node:path'
import {readFile} from 'node:fs/promises'
import assert from 'node:assert/strict'

const [port,dir,mode] = process.argv.slice(2)
assert.match(port,/^[0-9]{1,5}$/)
const visible=mode==='show'
const browser=await chromium.launch({channel:'chrome',headless:!visible,slowMo:visible?350:0})
const page=await browser.newPage({viewport:{width:1380,height:920}})
const errors=[]
page.on('pageerror',e=>errors.push(e.message))
const click=name=>page.getByRole('button',{name,exact:true}).first().click()
const nav=name=>page.locator('nav').getByText(name,{exact:true}).click()
async function stage(name){
  console.log(name)
  await page.screenshot({path:join(dir,name+'.png'),fullPage:true})
  if(visible) await page.waitForTimeout(3000)
}
async function finish(name){
  await page.getByText('Running isolated trials',{exact:false}).waitFor()
  const status=page.locator('.heading .badge:not(.RUNNING)')
  await status.waitFor({timeout:180000})
  const pending=page.waitForEvent('download')
  await click('Export BugDNA')
  const path=join(dir,name+'.json')
  await (await pending).saveAs(path)
  const run=JSON.parse(await readFile(path,'utf8')).investigation
  assert.equal(run.state,'COMPLETE',run.reason??'Incomplete checkout')
  assert.equal(new Set(run.trials.map(t=>t.id)).size,16)
  assert.deepEqual(run.result.repairs_from_f.map(r=>r.mask),[1,2])
  assert.equal(run.result.rows.find(r=>r.mask===4).verdict,'REJECTED')
  return run
}
try{
  await page.goto('http://127.0.0.1:'+port)
  await page.getByText('API connected').waitFor()
  await page.getByText('Start investigation',{exact:true}).waitFor()
  await stage('01-baselines')
  await click('Start investigation')
  const parent=await finish('parent')
  await stage('02-frontier')
  await page.locator('.rejected').click()
  await page.getByText('captured once failed').first().waitFor()
  await page.getByText('correct total failed').first().waitFor()
  await stage('03-false-fix')
  await nav('BugDNA')
  await click('Verify and replay')
  const child=await finish('child')
  assert.equal(child.provenance.parent.id,parent.id)
  await page.getByText(/MATCH · 0 differences/).waitFor()
  await stage('04-replay')
  await nav('DriftBench')
  await click('4–6 factors · Allocation')
  await page.getByText('shards',{exact:true}).first().waitFor()
  assert.equal(await page.locator('table').last().locator('tbody tr').count(),6)
  for(const extension of ['json','csv']){
    const pending=page.waitForEvent('download')
    await click(extension.toUpperCase())
    const file=await pending
    assert.deepEqual(await readFile(await file.path()), await readFile('../evidence/driftbench-S007.'+extension))
  }
  await stage('05-driftbench')
  await page.setViewportSize({width:390,height:844})
  // Visible Chrome can reserve part of the viewport for a vertical scrollbar.
  const {viewport,available,content}=await page.evaluate(()=>({
    viewport:window.innerWidth,
    available:document.documentElement.clientWidth,
    content:document.documentElement.scrollWidth
  }))
  console.log('Mobile widths (px)',{viewport,available,content})
  assert.equal(viewport,390)
  assert.equal(content,available,'Mobile dashboard overflows horizontally')
  assert.deepEqual(errors,[])
} catch(e) {
  await page.screenshot({path:join(dir,'error.png'),fullPage:true})
  throw e
} finally {
  await browser.close()
}
