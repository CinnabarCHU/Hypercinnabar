import {test} from 'node:test'
import assert from 'node:assert/strict'
import {mkdtempSync,readFileSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {apply} from '../index.mjs'
import {obtainAnalysis,registerWorkspace,workspaceAction} from '../capabilities.mjs'
import {registerPapers} from '../papers.mjs'

const file = name => readFileSync(new URL('../'+name,import.meta.url),'utf8')
test('no Acycle-specific system section, before any question',async()=>{
  const demoRoot=mkdtempSync(join(tmpdir(),'acycle-check-'))
  const registered=[], hooks={}
  try {
    await apply({agents:{list:()=>[]},on:(name,fn)=>{hooks[name]=fn},
      tools:{register:(d,o)=>registered.push([d,o])}}, {demoRoot})
    assert.ok(registered.length>0)
    for (const [,o] of registered) assert.equal(o.when({agent:{id:'empty'}}),false)
    assert.doesNotMatch(file('index.mjs'),/systemPrompt|return_to_chat|acycle_wtc_demo/)
    assert.doesNotMatch(file('live_profile.py'),/小波|WTC LIVE|LR04|ETP/)
  }finally{
    hooks.dispose?.()
    rmSync(demoRoot,{recursive:true,force:true})
  }
})

test('tool descriptions have no future script or reply templates',()=>{
  const ops=[], ctx={tools:{register:(d,o)=>ops.push([d,o])}}
  const t={}, current=()=>t
  registerWorkspace(ctx,current,()=>{},()=>{})
  registerPapers(ctx,current,()=>{})
  const prompts=JSON.parse(file('shot.json')).prompts
  const steps=[
    [{},'acycle_examples'],[{native:{}},'acycle_methods'],[{checked:{}},'acycle_configure'],
    [{job:'job'},'acycle_analysis'],[{figure:{},selection:{}},'acycle_points'],
    [{picked:{}},'acycle_display'],[{finalFigure:{}},'verify_papers']]
  assert.equal(prompts.length,steps.length)
  steps.forEach(([patch,name],i)=>{
    Object.assign(t,patch)
    t.active=workspaceAction(t)
    const visible=ops.filter(([,o])=>o.when({})).map(([d])=>d)
    assert.deepEqual(visible.map(d=>d.name),[name])
    const context=JSON.stringify(visible)
    assert.doesNotMatch(context,/演示|录制|第.+轮|本轮|前六轮|最后一轮|MPT|中更新世|通俗但严谨/)
    if(i===0)assert.doesNotMatch(context,/wtc|wavelet|小波|插值|相干/i)
    if(i<2)assert.doesNotMatch(context,/参数窗|参数框|配置窗|configure|4\s*kyr|按钮/)
    for(const prompt of prompts)assert(!context.includes(prompt))
  })
})
const job='same-form'
const pending={stage:'awaiting_review',review_id:job,computed:false,current:{max_period:256}}
const done={stage:'already_executed',analysis_id:job,executed_by:'user'}
for(const [op,state,sequence] of [
 ['run',pending,['inspect','execute']],['read',pending,['inspect']],
 ['run',done,['inspect','collect']],['read',done,['inspect','collect']]]){
 test(op+' / '+state.stage,async()=>{
   const seen=[]
   await obtainAnalysis(job,op,async q=>{
     assert.equal(q._review_id,job)
     seen.push(q.action)
     return q.action==='inspect'?state:{}
   })
   assert.deepEqual(seen,sequence)
 })
}
test('reject stale / closed / invalid state before execution',async()=>{
 for(const bad of [{...pending,review_id:'other'},{...done,analysis_id:'other'},
     {stage:'review_closed'},{...pending,validation_error:'invalid input'}]){
   const seen=[]
   await assert.rejects(obtainAnalysis(job,'run',async q=>{seen.push(q.action);return bad}))
   assert.deepEqual(seen,['inspect'])
 }
})
test('one read followed by duplicate confirmation computes once',async()=>{
 const t={active:'analysis'},executions=[]
 let tool
 const ctx={tools:{register:d=>{if(d.name==='acycle_analysis')tool=d}}}
 registerWorkspace(ctx,()=>t,async(_t,_exec,_op,args)=>obtainAnalysis(job,args.operation,async q=>{
    executions.push(q.action);return q.action==='inspect'?pending:{stage:'result'}
 }),()=>{})
 await tool.execute({operation:'read'},{})
 await Promise.all([tool.execute({operation:'run'},{}),tool.execute({operation:'run'},{})])
 assert.deepEqual(executions,['inspect','inspect','execute'])
})
test('chat execution leaves the review dialog behind and reports real progress',()=>{
 const execution=file('index.mjs').split("if(action==='analysis'&&t.job)")[1].split("if(action==='points'")[0]
 assert.match(execution,/bring\(t,'chat'\)/)
 assert.doesNotMatch(execution,/bring\(t,'matlab'\)/)
 assert.match(file('desktop/demoRun.m'),/set\(ui,'Visible','off'\)[\s\S]*?h=compute\(h\)/)
 const bar=file('desktop/studioProgress.m')
 assert.match(bar,/setAlwaysOnTop',win,true/)
 assert.match(bar,/setAutoRequestFocus',win,false/)
 assert.match(bar,/setFocusableWindowState',win,false/)
 assert.match(file('desktop/demoWtcSignif.m'),/for ii=1:mccount[\s\S]*progress.update\(ii\)/)
})
