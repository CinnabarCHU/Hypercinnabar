// Observe metadata at the actual SDK transport. Neither prompts, private reasoning, headers nor raw pages are logged.
import {appendFileSync,readFileSync} from 'node:fs'
import {randomUUID} from 'node:crypto'
const send=globalThis.fetch, path=process.env.CIP_WIRE
const p=JSON.parse(readFileSync(process.env.CIP_PROMPTS,'utf8'))
const add=(data)=>appendFileSync(path,JSON.stringify({...data,at:Date.now()})+'\n')
const blocked=s=>/cyclostratigraph\w*.{0,30}intercomparison|intercomparison.{0,30}cyclostratigraph|sinnesael.{0,50}(2019|intercomparison)|\bCIP(\b|[_0-9])|CIPII|10\.1016\/j\.earscirev\.2019\.102965|7556983|10871097|cyclostratigraphy\.org\/the-cip|hypercinnabar|acycle[_-]harness/i.test(s)
let seen=false
globalThis.fetch=async function(input,init){
 const u=new URL(typeof input==='string'||input instanceof URL?input:input.url)
 if(u.hostname!=='api.deepseek.com')return send(input,init)
 const id=randomUUID(),route=u.pathname
 if(route.endsWith('/messages')){
  const body=JSON.parse(typeof init.body==='string'?init.body:Buffer.from(init.body).toString())
  const summary=new Headers(init.headers).has('x-deepseek-harness-compact')
  const meta={kind:'model',id,route,model:body.model,thinking:body.thinking?.type,effort:body.output_config?.effort,max_tokens:body.max_tokens,summary}
  if(!seen&&!summary){
   const sys=JSON.stringify(body.system||'')
   const users=body.messages.filter(m=>m.role==='user').flatMap(m=>typeof m.content==='string'?[m.content]:m.content.map(c=>c.text||'')).join('\n')
   meta.tools=(body.tools??[]).map(t=>t.name)
   meta.workflow=sys.includes('Acycle research workflow')
   meta.assignment_in_user=users.includes(p.common+'\n\n'+p[process.env.CIP_CASE])
   meta.no_assignment_in_system=!sys.includes(p.common)
   seen=true
  }
  add(meta)
  if(!summary&&(meta.model!=='deepseek-flash'||meta.effort!=='max'||meta.thinking!=='enabled'||meta.max_tokens!==131072))throw Error('Unexpected Harness model configuration')
  if(meta.tools&&(!meta.workflow||!meta.assignment_in_user||!meta.no_assignment_in_system||!meta.tools.includes('acycle_analyze')))throw Error('Harness integration preflight failed')
  const res=await send(input,init);add({id,kind:'http',status:res.status})
  return res
 }
 if(!/\/tools\/(search|fetch)$/.test(route))return send(input,init)
 const body=JSON.parse(init.body)
 const request={id,kind:'literature',route,query:body.query,url:body.url}
 const reply=v=>new Response(JSON.stringify(v),{headers:{'Content-Type':'application/json'}})
 if(blocked(body.query||body.url||'')){
  add({...request,blocked:true});return reply(body.query?{results:[]}:{content:'Assignment material withheld.'})
 }
 const res=await send(input,init);request.status=res.status
 if(!res.ok){add(request);return res}
 const v=await res.clone().json()
 if(Array.isArray(v.results)){
  const safe=v.results.filter(h=>!blocked([h.url,h.title,h.snippet,h.summary].join(' ')))
  request.withheld=v.results.length-safe.length;request.urls=safe.map(h=>h.url)
  add(request);if(request.withheld)return reply({...v,results:safe})
 }else if(blocked(String(v.title)+' '+String(v.content))){
  add({...request,blocked:true});return reply({content:'Assignment material withheld.'})
 }else add(request)
 return res
}

