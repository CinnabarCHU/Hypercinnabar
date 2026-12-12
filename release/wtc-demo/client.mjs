// Execute the built demo through the pinned official tool executor; controlled attachment sink.
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {readFile,writeFile,copyFile,mkdir,access} from 'node:fs/promises'
import {createHash} from 'node:crypto'
import {setTimeout as wait} from 'node:timers/promises'
const dir=process.env.DEMO_ROOT, state=join(dir,'state'), evidence=resolve('wtc-evidence')
const require=createRequire(resolve('release/light-addon/validation-022/package.json'))
const load=async n=>import(pathToFileURL(require.resolve('@deepseek-ai/'+n)).href)
const {Context,Service}=await load('cordis')
const {default:Tools}=await load('dsh-tools')
const {default:System}=await load('dsh-system-prompt')
const Executor=await load('dsh-tool-executor-native')
const config=JSON.parse(await readFile(join(state,'native-plugin.json'))).config
const plugin=await import(pathToFileURL(join(dir,'index.mjs')).href)
const ctx=new Context()
const digest=b=>createHash('sha256').update(b).digest('hex')
class Attachments extends Service{
 constructor(c){super(c,'attachments')}
 async saveFile({data,name}){return {id:digest(data),name,bytes:data.length}}
 async saveImage({data,name,mediaType}){assert.equal(mediaType,'image/png');return {id:digest(data),name,mediaType,bytes:data.length}}
}
async function call(args,name='acycle_wtc_demo'){
 const signal=new AbortController().signal
 const toolSet=await ctx.tools.resolve({modelSelection:{provider:'deepseek',model:'deepseek-flash'},signal})
 try{
  const result=(await ctx.tools.execute({calls:[{type:'tool-call',id:'wtc-'+Date.now(),name,arguments:JSON.stringify(args)}],signal,toolSet})).results[0].result
  assert.ok(!result.isError,JSON.stringify(result).slice(0,450))
  const v=result.value
  if(!v.artifacts)return v
  console.log('Result:',v.dataset,v.action,v.window,v.figure,v.n,v.median_R2,v.visible)
  assert.ok(v.visible && v.presentation.images.length===1)
  const svg=await readFile(v.artifacts.svg)
  assert.ok(v.presentation.files.some(f=>f.key==='svg' && f.attachment.id===digest(svg)))
  assert.ok(v.presentation.display_markdown.includes('.svg') && v.presentation.display_markdown.includes('.png'))
  assert.ok(svg.includes('<svg') && (svg.includes('<path') || svg.includes('<polyline')))
  return v
 }finally{toolSet.dispose()}
}
try{
 for(const svc of [Tools,System,Executor,Attachments])await ctx.plugin(svc)
 for(const name of ['dsh-user-questions','dsh-tool-ask-user']){
   const service=await load(name);await ctx.plugin(service.default??service,{})
 }
 let questions=0,decision=1,reviews=0
 ctx.on('user-questions/request',async req=>{
   const q=req.questions[0]
   if(q.id==='cip_period')return {answers:[{id:q.id,selected:[q.options[1].label]}]}
   if(q.id==='review_wtc'){
     assert.ok(q.question.includes('MC')&&q.options[1].label.includes('Run'))
     const idx=reviews++===0?0:1
     if(idx)await writeFile(join(state,reviews===2?'manual.now':'cancel.now'),'1')
     console.log('Review choice:',reviews,idx)
     return {answers:[{id:q.id,selected:[q.options[idx].label]}]}
   }
   questions++
   assert.ok(q.question.includes('641')&&q.options.length===2)
   console.log('Official question, controlled response',questions,decision)
   return {answers:[{id:q.id,selected:[q.options[decision].label]}]}
 })
 await ctx.plugin(plugin,config)
 assert.ok(ctx.tools.schemas().some(t=>t.name==='acycle_wtc_demo'))
 for(let i=0;i<480;i++){if(await access(join(state,'desktop.json')).then(()=>true,()=>false))break;await wait(1000)}
 const plan={args:{action:'run',dataset:'china_lr04',review:true},mode:'test'}
 const core=await call({},'acycle_cip1')
 assert.equal(core.stage,'comparison')
 assert.deepEqual(core.period_kyr,[23,41,405]);assert.equal(core.table.length,7)
 assert.equal(core.rows,1146)
 assert.ok(Math.abs(core.short_mtm_m-.342)<.025 && Math.abs(core.long_hann_m-5.17)<.1)
 assert.ok(core.presentation.display_markdown.includes('Ages.csv'))
 const {artifacts,workspace_display,presentation,run_id,...data}=core
 await writeFile(join(evidence,'case1.json'),JSON.stringify(data,null,2))
 for(const [idx,filename] of Object.entries({png:'Core.png',svg:'Core.svg',ages:'Ages.csv',proxy:'Proxy.txt',mtm:'MTM.txt'}))await copyFile(artifacts[idx],join(evidence,filename))
 console.log('CIP1: verified MTM + Hann, kyr =',core.duration_kyr)
 const second=await call({channel:'red',choose_period:true,probe_m:12.3},'acycle_cip1')
 assert.deepEqual(second.period_kyr,[19,23,405]);assert.equal(second.table.length,8)
 assert.ok(second.table.some(row=>row[0]===12.3))
 console.log('CIP1 sensitivity:',second.duration_kyr)
 const c=await call({action:'download',url:'https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/china/cheng2016composite-noaa.txt',show_workspace:true})
 console.log('NOAA:',c.noaa?.retrieval,c.noaa?.rows,c.noaa?.unique_ages,c.workspace_display)
 assert.equal(c.noaa.retrieval,'downloaded')
 assert.equal(c.noaa.unique_ages,6111)
 assert.equal(c.workspace_display.china_visible,true)
 assert.equal(c.workspace_display.prepared_visible,false)
 const h=await call({action:'run',dataset:'china_lr04'})
 assert.equal(h.stage,'manual');assert.equal(questions,1)
 await assert.rejects(access(join(config.workspace,h.expected_files[0])))
 decision=0
 const handshake=async(request,done)=>{
   await writeFile(join(state,request),'1')
   for(let i=0;i<200;i++){
     if(await access(join(state,done)).then(()=>true,()=>false))return
     await wait(250)
   }
   throw Error('GUI timeout: '+done)
 }
 const review=await call(plan.args)
 assert.equal(review.stage,'awaiting_review')
 assert.equal(review.computed,false);assert.ok(!review.artifacts)
 assert.equal(review.defaults.phase_threshold,.5);assert.equal(review.current.phase_threshold,.7)
 assert.equal(review.preparation.record.mode,'auto')
 await handshake('invalid.now','invalid')
 const invalid=await call({action:'inspect'})
 assert.match(invalid.validation_error,/integer/)
 await assert.rejects(call({action:'execute'}),/integer/)
 await handshake('edit.now','edited')
 const check=await call({action:'inspect'})
 assert.equal(check.human_changes.monte_carlo.to,500)
 assert.equal(check.current.min_period,8);assert.equal(check.current.phase_threshold,.65)
 console.log('Ready for execution:',JSON.stringify(check.human_changes))
 const a=await call({action:'execute',show_result:true})
 assert.equal(a.executed_by,'harness');assert.equal(a.analysis_id,review.review_id)
 assert.equal(a.n,641);assert.ok(Math.abs(a.median_R2-.6447517319)<1e-5)
 assert.ok(a.form_closed);assert.equal(a.parameters.monte_carlo,500)
 assert.equal(a.selection_count,0);assert.equal(questions,2)
 assert.equal((await call({action:'points'})).selection_count,0)
 assert.ok(a.workspace_display.lr_visible&&a.workspace_display.prepared_visible)
 await mkdir(evidence,{recursive:true})
 for(const k of ['svg','png','mat'])await copyFile(a.artifacts[k],join(evidence,'WTC.'+k))
 await handshake('select.now','picked')
 const answer=await call({action:'points',include_plot:true})
 assert.equal(answer.selection_count,4)
 assert.ok(answer.points[2].within_coi&&answer.points[2].R2>.70&&answer.points[1].R2<.35)
 console.log('Selected: ',answer.points.map(p=>[p.id,p.age_ka,p.period_kyr,p.R2,p.ratio95]))
 for(const k of ['svg','png'])await copyFile(answer.artifacts[k],join(evidence,'Picked.'+k))
 const pick=(v,fields)=>Object.fromEntries(fields.map(k=>[k,v[k]]))
 const meta=pick(review,['defaults','proposed','agent_changes','stage','series_1','series_2','computed'])
 const ev=pick(answer,['age_axis','phase_convention','threshold','nearby','points','series_1','series_2','selection_count','composite_note','marine_note'])
 assert.ok(ev.composite_note.includes('425')&&ev.marine_note.includes('tuned'))
 await writeFile(join(evidence,'reading.json'), JSON.stringify({parameters:answer.parameters,changes:check.human_changes,points:answer.points,review:meta,evidence:ev},null,2))
 const b=await call({action:'restyle',min_period:10,max_period:100,palette:'turbo',arrows:false})
 assert.equal(b.figure,a.figure);assert.equal(b.window,a.window);assert.equal(b.median_R2,a.median_R2)
 assert.equal(b.min_period,10);assert.equal(b.max_period,100);assert.equal(b.arrows,false)
 const last=await call({action:'export'})
 assert.equal(last.figure,a.figure);assert.equal(last.selection_count,4);assert.equal((await call({action:'clear_points'})).selection_count,0);assert.equal(last.arrows,false)
 await copyFile(b.artifacts.png,join(evidence,'restyle.png'))
 const own=await call(plan.args)
 assert.equal(own.executed_by,'user')
 assert.equal(own.event,'user_completed')
 assert.ok(own.history.some(item=>item.event==='user_started'))
 console.log('Signals:',own.history.map(item=>item.event),own.event)
 assert.equal(own.action,'wait')
 assert.equal(own.review.human_changes.monte_carlo.to,350)
 assert.equal(own.parameters.monte_carlo,350)
 assert.notEqual(own.analysis_id,a.analysis_id)
 const again=await call({action:'execute'})
 const fetched=await call({action:'collect'})
 for(const r of [again,fetched]){
    assert.equal(r.analysis_id,own.analysis_id)
    assert.equal(r.artifacts.mat,own.artifacts.mat)
    assert.equal(r.reused,true)
 }
 await copyFile(own.artifacts.mat,join(evidence,'Self.mat'))
 await copyFile(own.artifacts.svg,join(evidence,'Self.svg'))
 await writeFile(join(evidence,'handoff.json'),JSON.stringify({manual:own.review,chat:a.review,origin:own.executed_by,autoReceived:own.action,reused:again.reused},null,2))
 console.log('Automatic return and manual retrieval verified; same analysis and file, 350 pairs.')
 const closed=await call(plan.args)
 assert.equal(closed.stage,'review_closed');assert.equal(closed.event,'user_cancelled')
 assert.equal((await call({action:'collect'})).stage,'review_closed')
 console.log('Cancellation verified; no stale result')
 await writeFile(join(evidence,'verification.json'),JSON.stringify({model:plan.mode,first:a.median_R2,nativeQuestions:questions,workspaceVerified:true,sameWindow:true,svgMatched:true,preview:true,attachmentSink:'controlled'},null,2))
 await writeFile(join(state,'client.ok'),'1')
}finally{await writeFile(join(state,'client.done'),'1');await ctx.fiber.dispose()}
