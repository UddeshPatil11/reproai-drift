export type Config = Record<string, boolean>
type Snapshot = {working: Config; failing: Config}
export type Fixture = {id:string; name:string; keys:string[]; snapshot:Snapshot; confirmations:number}
export type Summary = {id:string; parent_id?:string; started:string; ended:string|null; state:string; reason:string|null; completed:number; blocked:number}
type Outcome = {target?:string; signature?:string; guards?:Config; reason?:string}
type Trial = {id:string; elapsed_ms:number; outcome:Outcome; phases_ms?:Record<string,number>; timeout_phase?:string}
export type Row = {mask:number; verdict:string; config:Config; reason:string|null; trials:Trial[]}
export type Run = Omit<Summary,'completed'|'blocked'> & {
  snapshot:Snapshot; manifest:{keys:string[]; configurations:number; confirmations:number; fixture_id:string}
  provenance?:{runtime:Record<string,string>;policy:object;parent:null|{id:string;sha256:string}}
  trials:(Trial & {mask:number;attempt:number})[]
  result:null | {rows:Row[]; conclusive:number; repairs_from_f:{mask:number;changes:string[]}[]|null;
    triggers_from_g:{mask:number;changes:string[]}[]|null}
}
let token = ''
export async function request(path:string, body?:object) {
  if(!token) {
    const session = await fetch('/api/v1/session',{headers:{'X-Drift-Bootstrap':'1'}})
    if(!session.ok) throw Error('Local session unavailable')
    token = (await session.json()).token
  }
  const response = await fetch('/api/v1'+path, {
    method:body?'POST':'GET', headers:{'X-Drift-Token':token,'Content-Type':'application/json'},
    body: body ? JSON.stringify(body):undefined
  })
  if(response.status===403) token=''
  if(!response.ok) throw Error((await response.json()).detail || 'Service unavailable')
  return response
}

export async function get<T>(path:string):Promise<T> {
  return (await request(path)).json()
}

export async function download(id:string) {
  const response = await request('/runs/'+id+'/bugdna')
  const anchor = document.createElement('a')
  anchor.href = URL.createObjectURL(await response.blob())
  anchor.download = 'bugdna-'+id+'.json'
  anchor.click()
  setTimeout(()=>URL.revokeObjectURL(anchor.href),1000)
}
