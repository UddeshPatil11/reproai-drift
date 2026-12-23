import {useState} from 'react'
import {ArrowRight, Check, ChevronDown, CircleAlert, CircleCheck, GitBranch, ShieldCheck, X} from 'lucide-react'
import type {Config, Row, Run} from './api'

export const words=(str:string)=>str.toLowerCase().replaceAll('_',' ')
const flag=(value:boolean)=>value?'On':'Off'
const names:Record<string,string>={coupon:'Coupon',express:'Express checkout',ignore_mismatch:'Ignore mismatch'}
const label=(key:string)=>names[key]||words(key)

export function Status({value}:{value:string}) {
  const ok=['VERIFIED','COMPLETE','PASS'].includes(value)
  return <span className={'badge '+value}>{ok?<CircleCheck/>:<CircleAlert/>}{words(value)}</span>
}

export function DriftScan({snapshot}:{snapshot:Run['snapshot']}) {
  return <section className="panel"><h2>DriftScan</h2>
    <div className="scroll"><table><thead><tr><th>Configuration</th><th>Working · G</th><th>Failing · F</th></tr></thead>
    <tbody>{Object.keys(snapshot.working).map(k=><tr key={k}><td><code>{k}</code></td>
      <td>{flag(snapshot.working[k])}</td><td>{flag(snapshot.failing[k])}</td></tr>)}</tbody></table></div>
  </section>
}

const points=[[50,139],[200,46],[200,139],[364,46],[200,232],[364,139],[364,232],[514,139]]
function MapView({run,inspect}:{run:Run;inspect:(i:number)=>void}) {
  const rows=run.result?.rows??[]
  const repairs=run.result?.repairs_from_f??[]
  return <section className="panel map">
    <h2><GitBranch/>Configuration map</h2>
    <svg className="graph" viewBox="0 0 564 278" aria-label="One-factor transitions from failing to working">
      {points.map(([x,y],i)=>points.map(([xx,yy],j)=>{
        if(j<=i||![1,2,4].includes(i^j))return null
        const direct=i===0&&repairs.some(r=>r.mask===j)
        return <path key={j} d={`M${x} ${y} C${x+76} ${y},${xx-76} ${yy},${xx} ${yy}`}
          fill="none" stroke={direct?'#42e0c0':'#37444c'} strokeWidth={direct?2.2:1.5}/>
      }))}
      {points.map(([x,y],i)=>{
        const row=rows.find(r=>r.mask===i)
        const title=i===0?'Failing':i===7?'Working':i.toString(2).padStart(3,'0')
        const active=repairs.some(r=>r.mask===i)
        return <g key={i} className={'node '+(row?.verdict??'')+(active?' selected':'')}
            transform={`translate(${x},${y})`} role={row?'button':undefined} tabIndex={row?0:undefined}
            aria-label={title+' '+(row?.verdict??'pending')} onClick={()=>row&&inspect(i)}
            onKeyDown={e=>{if(row&&e.key==='Enter')inspect(i)}}>
          <rect x="-41" y="-17" width="82" height="34" rx="9"/>
          <circle cx="-28" cy="0" r="3.5" fill="currentColor"/>
          <text x="6" y="5" textAnchor="middle" fill="currentColor">{title}</text>
        </g>
      })}
    </svg>
    <div className="legend"><span>Verified</span><span>Rejected</span><span>Reproduced</span></div>
  </section>
}

export function Frontier({run,inspect}:{run:Run;inspect:(i:number)=>void}) {
  const list=run.result?.repairs_from_f
  const rejected=run.result?.rows.filter(r=>r.verdict==='REJECTED')??[]
  return <section className="panel frontier"><h2><ShieldCheck/>Repair Frontier</h2>
    <div className="p-5 grid gap-3">
    {list?<>{list.map(r=><button className="repair" key={r.mask} onClick={()=>inspect(r.mask)}>
      <CircleCheck/><div><b>{r.changes.map(k=>label(k)).join(', ')}</b>
      <small>{r.changes.map(k=>flag(run.snapshot.failing[k])+' → '+flag(run.snapshot.working[k])).join(', ')} · Verified</small></div>
      <ArrowRight/></button>)}</>:<p>{run.ended?'Full coverage unavailable. Minimal repairs withheld.':'Waiting for all confirmations.'}</p>}
    {rejected.map(row=><button className="repair rejected" key={row.mask} onClick={()=>inspect(row.mask)}>
      <CircleAlert/><div><b>{run.manifest.keys.filter(k=>row.config[k]!==run.snapshot.failing[k]).map(label).join(', ')}</b>
      <small>Rejected · Payment guards failed</small></div><ArrowRight/></button>)}
    </div>
  </section>
}

function GuardList({values}:{values:Config}) {
  return <div className="flex gap-4 flex-wrap">{Object.entries(values).map(([k,v])=>
    <span key={k} className={'flex gap-1 items-center '+(v?'PASS':'FAIL')}>
      {v?<Check/>:<X/>}{words(k)} {v?'passed':'failed'}</span>)}</div>
}

function Details({row}:{row:Row}){
  return <div className="grid gap-3">
    {row.trials.map((t,i)=><div key={t.id} className="flex flex-wrap items-center gap-3">
      <code>#{i+1} · {t.elapsed_ms} ms</code>
      {t.outcome.reason||t.outcome.signature||t.outcome.target}
      {t.timeout_phase&&<span className="INCONCLUSIVE">Deadline exceeded during {t.timeout_phase}</span>}
      {t.outcome.guards&&<GuardList values={t.outcome.guards}/>}
      {t.phases_ms&&<small className="w-full">{Object.entries(t.phases_ms).map(([name,ms])=>words(name)+' '+ms+' ms').join(' · ')}</small>}
    </div>)}
  </div>
}

export function Results({run,view}:{run:Run;view:string}){
  const [open,setOpen]=useState<number|null>(null)
  const rows=run.result?.rows??[]
  const inspect=(i:number)=>{
    setOpen(i)
    requestAnimationFrame(()=>document.getElementById('row-'+i)?.scrollIntoView({block:'center'}))
  }
  return <>
    {view==='Overview'&&<div className="pair"><MapView run={run} inspect={inspect}/><Frontier run={run} inspect={inspect}/></div>}
    {view==='Repair Frontier'&&<Frontier run={run} inspect={inspect}/>}
    {view!=='Overview'&&run.result?.triggers_from_g?.map(t=><div className="notice" key={t.mask}>
      Minimal trigger from working · {t.changes.map(label).join(' + ')}</div>)}
    <section className="panel"><h2>CausalLab <span className="secondary">Experiment results</span></h2>
    {rows.length?<div className="scroll"><table className="experiments"><thead><tr><th>Mask</th>{run.manifest.keys.map(k=><th key={k}>{label(k)}</th>)}<th>Trials</th><th>Verdict</th><th/></tr></thead>
      {rows.map(row=><tbody key={row.mask} id={'row-'+row.mask}>
        <tr onClick={()=>setOpen(open===row.mask?null:row.mask)} className="clickable">
        <td><code>{row.mask.toString(2).padStart(3,'0')}</code></td>
        {run.manifest.keys.map(k=><td key={k}>{flag(row.config[k])}</td>)}
        <td>{row.trials.length}</td><td><Status value={row.verdict}/></td>
        <td><button aria-label={'Inspect mask '+row.mask} aria-expanded={open===row.mask}><ChevronDown/></button></td></tr>
        {open===row.mask&&<tr><td colSpan={7} className="whitespace-normal">
          <div className="mb-3">{run.manifest.keys.map(k=>label(k)+' '+flag(row.config[k])).join(' · ')}</div>
          <Details row={row}/></td></tr>}
      </tbody>)}</table></div>:<div className="p-5 grid gap-2">
      {run.trials.length?run.trials.map(t=><code key={t.id}>Mask {t.mask} · Trial {t.attempt} · {t.outcome.reason||t.outcome.signature||t.outcome.target} · {t.elapsed_ms} ms</code>):'No trials recorded yet.'}
    </div>}</section>
  </>
}
