import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdtemp,readFile,rm,writeFile} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {limits,model,effort,plan} from './budget.mjs'
const calls=(name,length)=>Array.from({length},(_,i)=>({type:'function_call',name,call_id:name+'-'+i}))
const payload=input=>({model,reasoning:{effort},input,tools:[{type:'function',name:'acycle_analyze',strict:false}]})
test('lookups, numerical jobs and other tools have independent allowances',()=>{
  const blocks=[...calls('acycle_catalog',26),...calls('skill',6),...calls('acycle_analyze',6),...calls('acycle_rerun',4),...calls('acycle_inspect',5),...calls('acycle_get_run',5)]
  const original=payload([...blocks,blocks[0],{type:'function_call_output',call_id:blocks[0].call_id,output:'finished'}])
  const p=plan(original,{lookup:31},10)
  assert.equal(p.reason,null);assert.equal(p.body,original)
  assert.deepEqual(p.counts,{lookup:32,science:10,other:10})
})
test('reserve the next round on any threshold without editing model history, effort or tool schemas',()=>{
  for(const [state,number,why] of [[{science:limits.science},2,'science'],[{lookup:limits.lookup},7,'lookup'],[{other:limits.other},9,'other'],[{},limits.requests,'requests']]){
    const b=payload([{role:'user',content:'opaque'},{type:'function_call_output',call_id:'1',output:'opaque'}])
    const result=plan(b,state,number)
    assert.equal(result.reason,why);assert.deepEqual(result.body,{...b,tool_choice:'none'});assert.equal(b.tool_choice,undefined)
  }
})
test('transport preserves the same request, records only metadata, and blocks a second reserved inference',async()=>{
  const dir=await mkdtemp(join(tmpdir(),'blind-budget-')), log=join(dir,'wire'),state=join(dir,'counts'), original=globalThis.fetch
  process.env.HARNESS_TEST_WIRE_LOG=log;process.env.ACYCLE_BLIND_COUNTS=state
  let posted
  globalThis.fetch=async(_,i)=>{posted=JSON.parse(i.body);return new Response('event: response.completed\ndata: '+JSON.stringify({type:'response.completed',response:{model,usage:{input_tokens:7,output_tokens:3},output:['no-raw-text-in-log']}})+'\n\n',{headers:{'content-type':'text/event-stream'}})}
  try{
    await writeFile(state,JSON.stringify({science:limits.science}))
    await import('./wire.mjs')
    const b=payload([{role:'user',content:'no-raw-text-in-log'}])
    const send=x=>fetch('https://api.openai.com/v1/responses',{method:'POST',body:JSON.stringify(x)})
    await assert.rejects(send({...b,reasoning:{effort:'xhigh'}}),/differs/)
    const response=await send(b);await response.text()
    assert.deepEqual(posted,{...b,tool_choice:'none'});await assert.rejects(send(b),/reserved/)
    await new Promise(r=>setImmediate(r))
    const logText=await readFile(log,'utf8'), objects=logText.trim().split('\n').map(x=>JSON.parse(x))
    assert.ok(!logText.includes('no-raw-text-in-log'))
    assert.ok(objects.some(x=>x.kind==='served'&&x.model===model&&x.output_tokens===3))
  } finally {globalThis.fetch=original;delete process.env.HARNESS_TEST_WIRE_LOG;delete process.env.ACYCLE_BLIND_COUNTS;await rm(dir,{recursive:true,force:true})}
})
