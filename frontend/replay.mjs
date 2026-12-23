// S006 regression check on the isolated local copy of the reviewed S005 run.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

const browser = await chromium.launch({ channel: 'chrome', headless: true })
try {
  const page = await browser.newPage({viewport:{width:1440,height:980}})
  const errors = []
  page.on('pageerror',error=>errors.push(error.message))
  await page.goto('http://127.0.0.1:8766')
  const nav = name=>page.locator('nav').getByText(name).click()
  await page.getByText('API connected').waitFor()
  await nav('DriftBench')
  await page.getByText('Docker observations').waitFor()
  assert.equal(await page.locator('table').last().locator('tbody tr').count(),20)
  await page.screenshot({path:'../artifacts/benchmarks.png',fullPage:true})
  for(const format of ['json','csv']){
    const pending=page.waitForEvent('download')
    await page.getByRole('button',{name:format.toUpperCase()}).click()
    const file=await pending
    assert.deepEqual(await fs.readFile(await file.path()),await fs.readFile('../evidence/driftbench-S006.'+format))
  }
  await page.setViewportSize({width:390,height:844})
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),390)
  await page.setViewportSize({width:1440,height:980})
  await nav('History')
  await page.getByText('091e16d5',{exact:true}).click()
  await page.getByText('#091e16d5',{exact:true}).waitFor()
  await nav('BugDNA')
  await page.getByText('Verify and replay').click()
  await page.getByText(/Replay of #091e16d5/).waitFor({timeout:180000})
  const comparison=await page.getByText(/Replay of #091e16d5/).textContent()
  console.log(comparison)
  const pending=page.waitForEvent('download')
  await page.getByText('Export BugDNA').click()
  const file=await pending
  await file.saveAs('../artifacts/'+file.suggestedFilename())
  console.log(file.suggestedFilename())
  assert.match(comparison,/MATCH · 0 differences/)
  assert.deepEqual(errors,[])
}finally{
  await browser.close()
}
