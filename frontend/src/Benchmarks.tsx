import {useEffect,useState} from 'react'
import {BarChart3,Download,Timer} from 'lucide-react'
import {get,request} from './api'

type Score = {
  method:string; exact_cause:number; exact_repair:number; scorable:number
  recovered:number; required:number; false_verified:number; proposed:number
  rejected:number; inconclusive:number; configurations:number; trials:number; trial_ms:number
}
type Observation = {
  repeat:number; oracle_match:boolean; reproduced:boolean|null; seconds:number
  result:{fixture:string; state:string; conclusive:number; expected:number}
}
type Bench = {scenarios:number; summary:Score[]; observations:Observation[]; results_sha256?:string}
const fraction=(x:number,y:number)=> y ? x+' / '+y : '—'

export function Benchmarks(){
  const [data,setData]=useState<Bench>()
  const [error,setError]=useState('')
  const [wide,setWide]=useState(false)
  const stage=wide?'S007':'S006'
  const path=wide?'/benchmarks/wide/':'/benchmarks/'
  useEffect(()=>{
    let live=true
    get<Bench>(path+'json').then(value=>{if(live)setData(value)})
      .catch(e=>{if(live)setError(String(e))})
    return ()=>{live=false}
  },[path])
  async function save(format:string){
    try{
      const response=await request(path+format)
      const a=document.createElement('a')
      a.href=URL.createObjectURL(await response.blob())
      a.download='driftbench-'+stage+'.'+format
      a.click()
      setTimeout(()=>URL.revokeObjectURL(a.href),1000)
    }catch(e){setError(String(e))}
  }
  const selector=<div className="flex flex-wrap gap-2" aria-label="Benchmark suite">
    {[false,true].map(value=><button key={String(value)} aria-pressed={wide===value}
      className={wide===value?'primary':'outlineBtn'} onClick={()=>{
        if(value!==wide){setWide(value);setData(undefined);setError('')}
      }}>{value?'4–6 factors · Allocation':'1–3 factors · Payments'}</button>)}
  </div>
  if(!data)return <>{selector}<p role="status">{error||'Reading local evaluation…'}</p></>
  const max=Math.max(1,...data.summary.map(m=>m.trials))
  return <>
    <div className="heading">
      <div><h1>DriftBench</h1><p>{stage} · {data.scenarios} synthetic scenarios · {data.observations.length} measured sweeps</p></div>
      <div className="flex gap-2">{['json','csv'].map(f=>
        <button className="outlineBtn" key={f} onClick={()=>save(f)}><Download/>{f.toUpperCase()}</button>)}</div>
    </div>
    {selector}
    {error&&<div role="alert">{error}</div>}
    <div className="pair">{(['exact_cause','trials'] as const).map(field=>
      <section className="panel" key={field}><h2>{field==='trials'?<><Timer/>Trial budget used</>:<><BarChart3/>Exact causal sets</>}</h2>
        <div className="p-5 grid gap-4 charts">{data.summary.map(m=>
          <div className="grid items-center gap-3 grid-cols-[66px_1fr_62px]" key={m.method}>
            <span>{m.method}</span>
            <progress aria-label={m.method+' '+field} value={m[field]} max={field==='trials'?max:m.scorable}/>
            <code>{field==='trials'?m.trials:fraction(m.exact_cause,m.scorable)}</code>
          </div>)}</div>
      </section>)}</div>
    <section className="panel"><h2>Paired method comparison</h2>
      <div className="scroll"><table><thead><tr>{['Method','Exact repairs','Repairs found','Rejected','False verified','Inconclusive','Trial cost'].map(h=><th key={h}>{h}</th>)}</tr></thead>
      <tbody>{data.summary.map(m=><tr key={m.method}>
        <td>{m.method}</td><td>{fraction(m.exact_repair,m.scorable)}</td><td>{fraction(m.recovered,m.required)}</td>
        <td>{m.rejected}</td><td>{fraction(m.false_verified,m.proposed)}</td><td>{fraction(m.inconclusive,m.configurations)}</td>
        <td>{(m.trial_ms/1000).toFixed(1)} s</td>
      </tr>)}</tbody></table></div>
      <p className="p-5">Methods query the same recorded trials. Cost sums queried trial times. {wide?'The allocation suite contains no masking faults.':'Exact sets exclude deliberately inconclusive scenarios.'} Diff proposes a hypothesis only.</p>
    </section>
    <section className="panel"><h2>Docker observations</h2><div className="scroll"><table>
      <thead><tr>{['Scenario','Sweep','Status','Coverage','Oracle','Repeat','Wall time'].map(h=><th key={h}>{h}</th>)}</tr></thead>
      <tbody>{data.observations.map(({result:r,...o})=><tr key={r.fixture+o.repeat}>
        <td><code>{r.fixture}</code></td><td>{o.repeat}</td>
        <td className={r.state==='COMPLETE'?'PASS':'INCONCLUSIVE'}>{r.state}</td>
        <td>{fraction(r.conclusive,r.expected)}</td><td>{o.oracle_match?'Match':'Mismatch'}</td>
        <td>{o.reproduced===null?'Reference':o.reproduced?'Match':'Diverged'}</td><td>{o.seconds.toFixed(2)} s</td>
      </tr>)}</tbody>
    </table></div></section>
    {data.results_sha256&&<div className="text-xs text-slate-400 break-all">
      Evaluation SHA-256 · <code>{data.results_sha256}</code>
    </div>}
  </>
}
