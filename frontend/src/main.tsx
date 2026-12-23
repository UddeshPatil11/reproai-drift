import {useEffect, useState} from 'react'
import {createRoot} from 'react-dom/client'
import {Activity, Box, ChevronRight, CirclePlus, Database, Download, FlaskConical, GitCompareArrows,
  History, Layers, LayoutDashboard, Menu, Play, Plus, ShieldCheck, Workflow} from 'lucide-react'
import {download,get,request,type Fixture,type Run,type Summary} from './api'
import {DriftScan, Results, Status, words} from './Results'
import {Benchmarks} from './Benchmarks'
import './style.css'

const nav=[
  ['Overview',LayoutDashboard],['New Investigation',CirclePlus],['History',History],
  ['DriftScan',GitCompareArrows],['CausalLab',FlaskConical],['Repair Frontier',Workflow],['BugDNA',Database],
  ['DriftBench',Activity]
] as const
const date=(s:string)=>new Date(s).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'})

function App(){
  const [view,setView]=useState('Overview')
  const [menu,setMenu]=useState(false)
  const [fixture,setFixture]=useState<Fixture>()
  const [history,setHistory]=useState<Summary[]>([])
  const [selected,setSelected]=useState('')
  const [run,setRun]=useState<Run>()
  const [error,setError]=useState('')
  const [busy,setBusy]=useState(false)
  const [revision,setRevision]=useState(0)
  const [online,setOnline]=useState(false)
  const [comparison,setComparison]=useState<{parent_id:string;status:string;differences:unknown[]}>()
  const go=(next:string)=>{setView(next);setMenu(false);window.scrollTo(0,0)}
  function select(id:string){
    setRun(undefined); setSelected(id);setRevision(n=>n+1);go('Overview')
  }

  useEffect(()=>{
    let cancelled=false, timer:number
    async function refresh(){
      try {
        await get('/health')
        const [fixtures,items]=await Promise.all([get<Fixture[]>('/fixtures'),get<Summary[]>('/runs')])
        const id=selected||items[0]?.id
        const current=id?await get<Run>('/runs/'+id):undefined
        let diff
        if(current?.ended&&items.find(item=>item.id===id)?.parent_id){
          try{diff=await get<typeof comparison>('/runs/'+id+'/comparison')}
          catch{if(!cancelled)setError('Replay comparison unavailable. Check evidence integrity and version.')}
        }
        if(cancelled)return
        setComparison(diff)
        setFixture(fixtures[0]);setHistory(items);setRun(current);setOnline(true)
        timer=window.setTimeout(refresh,items.some(item=>!item.ended)?900:8000)
      }catch(e){
        if(!cancelled){setOnline(false);setError(String(e))}
      }
    }
    refresh()
    return ()=>{cancelled=true;clearTimeout(timer)}
  },[revision,selected])

  async function action(fn:()=>Promise<void>){
    setBusy(true);setError('')
    try{await fn()}catch(e){setError(String(e))}finally{setBusy(false)}
  }
  const blocked=history.some(item=>item.blocked)
  const active=history.some(item=>!item.ended)
  const start=()=>action(async()=>{
    const response=await request('/runs',{fixture_id:fixture?.id})
    select((await response.json()).id)
  })
  const exportButton=run?.ended&&<button className="outlineBtn" disabled={busy} onClick={()=>action(()=>download(run.id))}><Download/>Export BugDNA</button>
  const newButton=<button className="primary" onClick={()=>go('New Investigation')}><Plus/>New investigation</button>
  const total=run?run.manifest.configurations*run.manifest.confirmations:0
  const metrics=run&&[
    ['Configurations',run.result?.conclusive??'—', '/ '+run.manifest.configurations, Layers],
    ['Trials recorded',run.trials.length,'/ '+total,FlaskConical],
    ['Minimal repairs',run.result?.repairs_from_f?.length??'—','',ShieldCheck],
    ['Wall time',run.ended?((Date.parse(run.ended)-Date.parse(run.started))/1000).toFixed(1):'—','s',Activity],
  ] as const

  return <div className="shell">
    <aside className={menu?'visible':''}>
      <div className="brand"><Layers/>ReproAI <span>Drift</span></div>
      <nav>{nav.map(([name,Icon],i)=><div key={name}>
        {i===0&&<h3>Workspace</h3>}{i===3&&<h3>Investigation</h3>}
        <button aria-current={view===name?'page':undefined} onClick={()=>go(name)}><Icon/>{name}</button>
      </div>)}</nav>
      <div className="local"><Box/><div>Local workspace<small>SQLite · Docker</small></div></div>
    </aside>
    <main>
      <header><button className="burger" aria-label="Toggle navigation" onClick={()=>setMenu(!menu)}><Menu/></button>
        <span>Workspace</span><ChevronRight/>{view}
        <div className="ml-auto flex items-center gap-2"><i className={online?'lit':''}/>{online?'API connected':'Connecting'}</div>
      </header>
      <article>
        {error&&<div role="alert" className="notice">{error} <button onClick={()=>{setError('');setRevision(n=>n+1)}}>Retry connection</button></div>}
        {blocked&&<div className="notice">An interrupted trial needs cleanup. New investigations are blocked.</div>}
        {!online&&!error&&<p role="status">Connecting to local service…</p>}
        {view==='DriftBench'?<Benchmarks/>:fixture&&(view==='New Investigation'||(!run&&!history.length&&view!=='History'))?
          <><div><h1>New investigation</h1><p>Review the approved local fixture and both baselines before starting.</p></div>
          <section className="panel"><h2><Box/>{fixture.name} <span className="secondary">Synthetic fixture</span></h2>
          <div className="p-6 flex flex-wrap gap-5 items-center justify-between">
            <div>{fixture.keys.length} binary factors · {2**fixture.keys.length} configurations · {fixture.confirmations} trials each
            <small>Isolated Docker execution · No external services</small></div>
            <button className="primary" disabled={!online||busy||active||blocked} onClick={start}><Play/>{active?'Investigation running':'Start investigation'}</button>
          </div></section><DriftScan snapshot={fixture.snapshot}/></>:
          view==='History'?<><div className="heading"><h1>Investigation history</h1>{newButton}</div>
            <section className="panel">{history.length?history.map(h=><button key={h.id} className="history" onClick={()=>select(h.id)}>
              <code>{h.id.slice(0,8)}</code><span>{date(h.started)}</span><span>{h.completed} trials</span><Status value={h.state}/><ChevronRight/>
            </button>):<p className="p-6">No investigations yet.</p>}</section></>:
          run?<><div className="heading"><div>
            <div className="flex items-center gap-3"><h1>{view==='Overview'?'Checkout':view}</h1><Status value={run.state}/></div>
            <div className="meta"><code>#{run.id.slice(0,8)}</code> · {date(run.started)}</div></div>
            <div className="flex gap-3 flex-wrap">{exportButton}{newButton}</div></div>
            {run.reason&&<div className="notice" role="alert">{words(run.reason)} · Incomplete evidence. Exhaustive results withheld.</div>}
            {comparison&&<section className="panel p-5" role="status">
              Replay of #{comparison.parent_id.slice(0,8)} · {comparison.status} · {comparison.differences.length} differences
              {!!comparison.differences.length&&<pre>{JSON.stringify(comparison.differences,null,2)}</pre>}
            </section>}
            {!run.ended&&<div role="status"><p>Running isolated trials · {run.trials.length} of {total}</p><progress value={run.trials.length} max={total}/></div>}
            {view==='Overview'&&<div className="metrics">{metrics?.map(([name,value,unit,Icon])=>
              <div key={name}><span><Icon/>{name}</span><strong>{value} <em>{unit}</em></strong></div>)}</div>}
            {view==='DriftScan'?<DriftScan snapshot={run.snapshot}/>:view==='BugDNA'?
              <section className="panel"><h2><Database/>Portable investigation evidence</h2>
                <div className="grid gap-4 p-6"><p>{run.ended?'Download the JSON with trial reports, snapshots, checksums and replay instructions.':'Export becomes available when this investigation ends.'}</p>
                {run.state==='COMPLETE'&&<button className="primary w-fit" disabled={busy||active||blocked||!online}
                  onClick={()=>action(async()=>{
                    const response=await request('/runs/'+run.id+'/replays',{})
                    select((await response.json()).id)
                  })}><Play/>Verify and replay</button>}
                <pre>{JSON.stringify({manifest:run.manifest,provenance:run.provenance},null,2)}</pre></div></section>:
              <Results key={run.id} run={run} view={view}/>}
          </>:online&&<p>Loading investigation…</p>}
      </article>
    </main>
  </div>
}

createRoot(document.getElementById('root')!).render(<App/>)
