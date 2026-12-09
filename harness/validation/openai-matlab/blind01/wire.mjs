// Observe only wire settings, response model, token counts and completion status.
// No message text, reasoning, function arguments or credentials leave this hook.
import {appendFileSync,readFileSync} from 'node:fs'
import {randomUUID} from 'node:crypto'
import {model,effort,limits,plan} from './budget.mjs'
const fetch0=globalThis.fetch, dst=process.env.HARNESS_TEST_WIRE_LOG, state=process.env.ACYCLE_BLIND_COUNTS
const emit=x=>appendFileSync(dst,JSON.stringify(x)+'\n')
let n=0, reservedAccepted=false
async function observe(response,id){
  if(!response.body||!response.headers.get('content-type')?.includes('text/event-stream'))return
  const reader=response.body.pipeThrough(new TextDecoderStream()).getReader()
  let incomplete='', event=''
  try{
    for(;;){
      const part=await reader.read();if(part.done)break
      const lines=(incomplete+part.value).split('\n');incomplete=lines.pop()
      for(const str of lines){
        const s=str.trimEnd()
        if(!s){event='';continue}
        if(s.startsWith('event:')){event=s.slice(6).trim();continue}
        if(!s.startsWith('data:'))continue
        if(event&&!['response.created','response.completed','response.failed','response.incomplete'].includes(event))continue
        if(!event&&!/"type"\s*:\s*"response\.(?:created|completed|failed|incomplete)"/.test(s.slice(0,256)))continue
        let e;try{e=JSON.parse(s.slice(5))}catch{continue}
        if(!['response.created','response.completed','response.failed','response.incomplete'].includes(e.type))continue
        const r=e.response??{}, u=r.usage??{}
        emit({kind:'served',id,event:e.type,model:typeof r.model==='string'&&/^[a-zA-Z0-9_.-]{1,100}$/.test(r.model)?r.model:null,
          input_tokens:Number.isSafeInteger(u.input_tokens)?u.input_tokens:null,output_tokens:Number.isSafeInteger(u.output_tokens)?u.output_tokens:null,
          reasoning_tokens:Number.isSafeInteger(u.output_tokens_details?.reasoning_tokens)?u.output_tokens_details.reasoning_tokens:null})
      }
    }
  }finally{reader.releaseLock()}
}
if(dst&&state)globalThis.fetch=async function(input,init){
  const u=new URL(typeof input==='string'||input instanceof URL?input:input.url)
  if(u.origin!=='https://api.openai.com'||u.pathname!=='/v1/responses')return fetch0.call(this,input,init)
  if(reservedAccepted||n>=limits.requests)throw Error('The single reserved submission request has been used.')
  if(typeof init?.body!=='string')throw Error('Unable to audit the Responses payload.')
  const body=JSON.parse(init.body)
  if(body.model!==model||body.reasoning?.effort!==effort)throw Error('Refused: model or reasoning effort differs from the trial protocol.')
  const step=plan(body,JSON.parse(readFileSync(state,'utf8')),++n), b=step.body,id=randomUUID()
  emit({kind:'request',id,number:n,host:u.hostname,path:u.pathname,model:b.model,reasoning_effort:b.reasoning.effort,
    tool_choice:b.tool_choice??'auto',budget_reason:step.reason,counts_before:step.counts,
    max_output_tokens:b.max_output_tokens,tool_schemas:b.tools?.map(t=>({name:t.name,strict:t.strict}))})
  try{
    const res=await fetch0.call(this,input,step.reason?{...init,body:JSON.stringify(b)}:init)
    emit({kind:'response',id,status:res.status})
    if(step.reason&&res.ok)reservedAccepted=true
    if(res.ok)void observe(res.clone(),id).catch(()=>{})
    return res
  }catch(e){emit({kind:'transport_error',id,name:e.name});throw e}
}
