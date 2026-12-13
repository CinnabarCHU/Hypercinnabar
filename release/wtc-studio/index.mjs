/** Scoped DeepSeek Harness plugin for one explicitly started, seven-message take. */
import {createHash,randomUUID} from 'node:crypto'
import {existsSync,mkdirSync,readFileSync,writeFileSync,renameSync,rmSync,copyFileSync,appendFileSync} from 'node:fs'
import {join} from 'node:path'
import {setTimeout as sleep} from 'node:timers/promises'
import {attachOutputs,deliveryConfig,renderResult} from './attachments.mjs'
import {workspaceAction,registerWorkspace,obtainAnalysis} from './capabilities.mjs'
import {registerPapers} from './papers.mjs'
import {bridge} from './transport.mjs'
export const name='acycle-workspace'
export const inject=['tools','agents','acycleKeyboard']
const read=p=>JSON.parse(readFileSync(p,'utf8'))
function save(path,obj){
 const tmp=path+'.'+randomUUID()+'.tmp'
 writeFileSync(tmp,JSON.stringify(obj),{mode:0o600})
 renameSync(tmp,path)
}
const digest=v=>createHash('sha256').update(v).digest('hex')
const owner=a=>digest(String(a.session?.id??a.id))
const labels=['样例与原始曲线','选择分析工具并检查采样','预填参数并等候','从会话执行并读图','选点后追问','只保留 A 并重绘','从轨道到氧同位素']
const pending=a=>Boolean(a.inbox?.nextTurn?.length||a.inbox?.nextStep?.length)
async function bring(t,which){
 const target=which==='chat'?'chat':'matlab'
 const token=randomUUID()
 const command=join(t.dir,'state','focus.json')
 const ack=join(t.dir,'state','focused.json')
 save(command,{target,token})
 for(let n=0;n<120;n++){
    check(t)
    if(existsSync(ack)&&read(ack).token===token)return
    await sleep(100)
 }
 throw Error('未能激活演示窗口。')
}
function note(t,message){
 appendFileSync(join(t.dir,'steps.log'),new Date().toISOString()+'  '+message+'\n',{mode:0o600})
}
function status(t,stage,detail){
 note(t,detail)
 save(join(t.dir,'state','progress.json'),{stage,detail,time:Date.now(),index:t.index})
}
function check(t){
 t.cancel.signal.throwIfAborted()
 if(existsSync(join(t.dir,'state','STOP')))throw Error('已停止本次录制。')
 if(Date.now()>t.expires)throw Error('录制超过等待上限。')
}
async function pause(t,ms){
 check(t)
 await sleep(ms,undefined,{signal:t.cancel.signal})
 check(t)
}
function finish(t,err){
 if(t.finished)return
 t.finished=true
 t.cancel.abort()
 const message=err?(err.message||String(err)):'七轮完成。所有结果已保存在本次目录。'
 if(err)save(join(t.dir,'state','STOP'),{at:Date.now()})
 status(t,err?'failed':'done',message)
}
async function bridgeCall(t,opts,signal){
 check(t)
 const out=await bridge(t.cfg,{...opts,_owner:t.id},signal??t.cancel.signal)
 check(t)
 return out
}
function snapshot(t,v,base){
 const dir=join(t.dir,'Results')
 mkdirSync(dir,{recursive:true})
 for(const k of ['png','svg','csv','mat']){
   const f=v.artifacts?.[k]
   if(f)copyFileSync(f,join(dir,base+'.'+k))
 }
 save(join(dir,base+'.json'),{action:v.action,analysis_id:v.analysis_id,review:v.review,
   parameters:v.parameters,points:v.points,display_checks:v.display_checks,median_R2:v.median_R2,coverage95:v.coverage95,
   time_order:v.time_order,changes:v.R2_change_youngest_minus_oldest,control_source:v.control_source})
}
function verifyClicks(t,v,remaining=2){
 const targets=[[1000,128],[1250,41]].slice(0,remaining)
 if(v.analysis_id!==t.job||v.selection_count!==remaining||v.points?.length!==remaining||
    targets.some(([x,y],k)=>{
      const p=v.points[k]
      return p.id!=='AB'[k]||Math.abs(p.age_ka-x)>2||Math.abs(Math.log2(p.period_kyr/y))>.05001||
        !Number.isFinite(p.R2)||!Number.isFinite(p.at_100?.R2)||!Number.isFinite(p.xwt_ratio95)
    }))throw Error('当前选点与本次图像不匹配。')
 if(t.selection&&v.points.some((p,i)=>['age_ka','period_kyr','R2','phase_deg','ratio95','xwt_ratio95'].some(k=>p[k]!==t.selection.points[i][k])))
    throw Error('选点读数在导出中发生变化。')
}
async function work(t,ctx,exec,action,args){
 const signal=AbortSignal.any([exec.signal,t.cancel.signal])
 const call=opts=>bridgeCall(t,opts,signal)
 const dataset='lr04_etp'
 if(action==='examples'){
   await bring(t,'matlab')
   const v=await call({action:'prepare',dataset,show_workspace:true})
   const view=v.workspace_display
   if(v.stage!=='native'||v.resampled||!view?.refreshed||!view.etp_visible||
      !view.native_visible||view.resampled_visible||v.native.rows.join()!=='1251,2001')
      throw Error('首轮需要两条保留原始采样的样例。')
   const folder=join(t.dir,'Results')
   mkdirSync(folder,{recursive:true})
   const nativePath=join(folder,'Native.png')
   copyFileSync(v.artifacts.png,nativePath)
   await pause(t,1500*t.pace)
   await bring(t,'chat')
   const delivered=await attachOutputs(ctx,v,t.cfg.workspace,exec,{...deliveryConfig(t.cfg),presentOutputs:false})
   const image=delivered.presentation?.images?.[0]
   if(!image?.attachment||image.original_sha256!==digest(readFileSync(nativePath)))
       throw Error('原始曲线与会话附件不一致。')
   t.native={...v.native,sha256:image.original_sha256,resampled:false}
   save(join(folder,'Native.json'),t.native)
   return {action:'examples',source:'Acycle Examples',series:['LR04','La04 ETP'],age_ka:v.native.age_ka,
     original_rows:v.native.rows,intervals_kyr:v.native.intervals_kyr,
     shared_age_axis:true,resampled:false,presentation:delivered.presentation}
 }
 if(action==='check'){
   const v=await call({action:'run',dataset})
   if(!t.native||v.stage!=='needs_interval'||v.default_kyr!==1||v.computed||v.resampled||
      v.native.hashes.join()!==t.native.hashes.join())throw Error('采样检查失败。')
   t.checked={action:'check',tool:'Acycle WTC (wavelet coherence)',quality:v.quality,stage:v.stage,LR04_kyr:v.native.intervals_kyr[0],ETP_kyr:v.native.intervals_kyr[1],
     computed:false,resampled:false,reason:v.reason,default_kyr:v.default_kyr,linear_interpolation:v.grid}
   return t.checked
 }
 if(action==='configure'){
   const requested=Number((t.confirmedText??t.typing?.text)?.match(/(\d+(?:\.\d+)?)\s*kyr\b/i)?.[1])
   if(!t.checked||![1,4].includes(requested))throw Error('当前工作区不支持该采样间隔。')
   status(t,'resampling','按本轮确认的间隔从原始样例生成共同网格。')
   await bring(t,'matlab')
   const review=await call({action:'run',dataset,step_kyr:requested,min_period:16,max_period:128,review:true,show_result:true})
   const prep=review.preparation
   if(prep?.source?.step_kyr!==requested||prep.record?.rows!==2000/requested+1||(requested===4&&!prep.workspace_display?.matched_visible)||
       review.current?.max_period!==128)throw Error('参数窗与确认的输入不符。')
   save(join(t.dir,'source.json'),prep.source)
   if(review.stage!=='awaiting_review'||review.computed||!review.review_id)throw Error('没有收到本次参数窗口。')
   t.job=review.review_id
   t.input=prep.source
   status(t,'review','待确认的参数窗已打开。')
   await pause(t,1400*t.pace)
   await bring(t,'chat')
   return {action:'configure',stage:'awaiting_review',computed:false,step_kyr:requested,
      n:prep.record.rows,proposed:review.current,run_options:review.run_options,
      editable:review.editable}
 }
 if(action==='analysis'&&t.job){
   await bring(t,'chat')
   const operations=[]
   const v=await obtainAnalysis(t.job,args.operation,async opts=>{
     operations.push(opts.action)
     if(opts.action==='execute')status(t,'executing','正在使用已确认的参数。')
     if(opts.action==='collect')status(t,'collecting','正在读取同一分析的已有结果。')
     return call(opts)
   })
   if(v.stage==='awaiting_review')return v
   if(v.analysis_id!==t.job||v.review?.review_id!==t.job||v.n!==t.input.aligned_rows||v.step_kyr!==t.input.step_kyr||
      !['harness','user'].includes(v.executed_by)||v.review?.executed_by!==v.executed_by||
      (v.executed_by==='user' && !v.reused)||v.selection_count!==0||
      v.spectral_summary?.bands?.length!==21||!v.artifacts?.svg)
      throw Error('当前分析的参数、频带或计算结果不完整。')
   save(join(t.dir,'Results','Execution.json'),{analysis_id:t.job,executed_by:v.executed_by,
     operations,reused:!!v.reused})
   snapshot(t,v,'01_WTC')
   save(join(t.dir,'Results','Bands.json'),v.spectral_summary)
   status(t,'computed','已收到计算结果。')
   await pause(t,2800*t.pace)
   await bring(t,'chat')
   const delivered=await attachOutputs(ctx,v,t.cfg.workspace,exec,deliveryConfig(t.cfg))
   const image=delivered.presentation?.images?.[0]
   if(!image?.attachment || image.original_sha256!==digest(readFileSync(join(t.dir,'Results','01_WTC.png'))))
       throw Error('首张图与聊天附件不匹配。')
   t.figure={image:image.attachment,sha256:image.original_sha256}
   return {action:'interpret',executed_by:v.executed_by,parameters:v.parameters,step_kyr:v.step_kyr,n:v.n,changes:v.review.human_changes,
     analysis_id:t.job,figure_attachment:t.figure.image,sha256:t.figure.sha256,presentation:delivered.presentation,
     summary:v.spectral_summary,age_axis:'0–2000 ka, older on the right',series:['LR04','La04 ETP'],
     legend:{XWT:'log2 normalized cross-wavelet power',WTC:'squared coherence',contours:'pointwise 95%',pale_edges:'cone of influence',arrows:'relative phase, right 0°, left 180°'}}
 }
 if(action==='points'&&t.selection){
   status(t,'inspect','读取已选网格与对应的两幅谱图。')
   await bring(t,'matlab')
   const v=await call({action:'points',include_plot:true})
   verifyClicks(t,v)
   if(!v.artifacts?.csv||!v.parameters.significance)throw Error('找不到标记图或采样表。')
   snapshot(t,v,'02_AB')
   await bring(t,'chat')
   const img=await attachOutputs(ctx,{run_id:v.run_id,artifacts:{png:v.artifacts.png}},t.cfg.workspace,exec,{...deliveryConfig(t.cfg),presentOutputs:false})
   const rec=img.presentation?.images?.[0]
   if(!rec?.attachment||rec.original_sha256!==digest(readFileSync(join(t.dir,'Results','02_AB.png'))))
      throw Error('选点图与会话图片不一致。')
   t.picked={image:rec.attachment,sha256:rec.original_sha256}
   return {action:'points',analysis_id:t.job,figure_attachment:t.picked.image,sha256:t.picked.sha256,
     targets_ka_kyr:t.selection.targets_ka_kyr,points:v.points,
     intervals:v.spectral_summary.bands.filter(b=>b.age_ka[1]-b.age_ka[0]>=1000),
     note:'Clicks on WTC snap to the nearest age and log-period. at_100 is a separate readout at the scale nearest 100 kyr at that age. Local bands use valid cells within 20 kyr either side. ratio95 > 1 crosses the pointwise threshold.'}
 }
 if(action==='restyle'&&t.picked){
   status(t,'styling','更新两幅图的配色、等值线和相位显示。')
   await bring(t,'matlab')
   const v=await call({action:'restyle',palette:'turbo',significance:false,arrows:true,full_phase:true,
       phase_threshold:0,coi:true,show_result:true,keep_first:true})
   verifyClicks(t,v,1)
   const p=v.parameters
   if(!p.full_phase||p.significance||!p.arrows||p.phase_threshold!==0||!p.coi||p.palette!=='turbo'||
      p.min_period!==8||p.max_period!==256||!v.display_checks?.wtc?.drawn||!v.display_checks?.xwt?.drawn)
      throw Error('全图相位或显示参数未通过核验。')
   const shown=await call({action:'movie_show',job:t.job})
   if(!shown.verified||shown.job!==t.job)throw Error('原始矩阵或 A 发生变化。')
   snapshot(t,v,'03_Turbo')
   status(t,'repainted','已核对原始矩阵、全图相位箭头，保留 A 并移除 B。')
   await pause(t,2500*t.pace)
   await bring(t,'chat')
   const out=await attachOutputs(ctx,v,t.cfg.workspace,exec,deliveryConfig(t.cfg))
   const rec=out.presentation?.images?.[0]
   if(!rec?.attachment||rec.original_sha256!==digest(readFileSync(join(t.dir,'Results','03_Turbo.png'))))
       throw Error('最终图与聊天附件不一致。')
   t.finalFigure={image:rec.attachment,sha256:rec.original_sha256}
   return {action:'restyle',analysis_id:t.job,presentation:out.presentation,
      colormap:p.palette,show_95_contours:p.significance,coi_shading:p.coi,markers:'A',removed:'B',
      phase_arrows:'Across both scalograms, regular display spacing, no significance or coherence mask.',
      unchanged:'Same original matrices, age limits, period limits and point readouts.'}
 }
 throw Error('未找到当前操作所需的 Acycle 数据。')
}
const messageText=m=>m?.content?.filter(p=>p.type==='text').map(p=>p.text).join('').trim()
function exchange(c,client,op,nonce){
  const idle={type:'idle'},t=c.take
  if(!t||t.finished){
    if(!c.take&&['poll','occupied'].includes(op)){c.ui=Date.now();c.empty=op==='poll'}
    return idle
  }
  const d=t.typing
  if(!d||!t.bound())return idle
  try{check(t)}catch(e){finish(t,e);return idle}
  if(d.client&&client!==d.client)return idle
  if(op==='cancel'&&nonce===d.nonce){
    finish(t,Error('输入时焦点或草稿已变化。停止发送并保留当前草稿。'))
    return idle
  }
  if(d.ready)return idle
  if(!d.client&&op==='occupied'){
    finish(t,Error('输入框已有草稿、附件或其他待发内容。已保留原内容并停止。'))
    return idle
  }
  if(c.a.status!=='idle'||pending(c.a))return idle
  if(op==='poll'&&!d.client){
    d.client=client
    d.ping=Date.now()
    note(t,'已连接本场输入框，开始逐字输入。')
    return {type:'type',nonce:d.nonce,text:d.text,ms:t.ms}
  }
  if(!d.client||d.nonce!==nonce||!['keep','submit'].includes(op))return idle
  d.ping=Date.now()
  if(op==='submit')d.ready=true
  return {type:'ok'}
}
async function sendThroughComposer(t,a,text){
  const before=a.session.seq
  const d=t.typing={text,ready:false,nonce:randomUUID(),client:null,ping:Date.now()}
  t.outbound=null
  for(;;){
    check(t)
    const user=a.session.snapshotEvents(before).find(e=>e.type==='user/message')
    if(user){
      if(!d.ready||messageText(user.data)!==text)throw Error('会话已收到另一条消息。自动输入停止。')
      t.outbound=user.data.id
      if(t.active==='configure')t.confirmedText=messageText(user.data)
      t.typing=null
      note(t,'本轮文字已通过目标会话的输入框提交。')
      return before
    }
    if(Date.now()-d.ping>(d.ready?25000:d.client?5500:17500))
      throw Error(d.ready?'未检测到本轮消息，已停止，避免重复发送。':'没有收到 LIVE 输入框回执。请保持会话可见并检查插件是否加载。')
    await pause(t,85)
  }
}
function settled(a,seq){
 const list=a.session.snapshotEvents(seq)
 const turn=list.filter(e=>e.type==='turn/end').at(-1)
 if(!turn||!['completed','stop'].includes(turn.data.reason?.kind))
   throw Error('本轮对话未正常完成，已停止自动发送。请检查 Harness 的模型状态或取消提示。')
}
function recordReading(t,a,before){
 // Only the final visible answer. Never export reasoning, request headers, chat history or logs.
 const events=a.session.snapshotEvents(before)
 const reply=events.filter(e=>e.type==='assistant/message').at(-1)?.data?.message
 const answer=messageText(reply)
 if(!answer)throw Error('解读轮没有可展示的回答。')
 const model=String(reply?.source?.model??'')
 const current=[t.figure,t.picked,t.finalFigure][t.index-3]
 const name=['Reading','Followup','Style'][t.index-3]
 const id=current.image.attachmentId
 const matchingImage=v=>{
    if(!v||typeof v!=='object')return false
    if(v.type==='image'&&v.attachment?.attachmentId===id&&!v.offloaded)return true
    return Object.values(v).some(matchingImage)
 }
 const image=events.some(e=>e.type==='tool/result'&&matchingImage(e.data))
 const safe=answer.replace(/https?:\/\/\S+/g,'[链接]').replace(/sk-[\w-]{10,}/g,'[已隐藏]')
 save(join(t.dir,'Results',name+'.json'),{analysis_id:t.job,model:model.slice(0,70),image_sha256:current.sha256,
    image_in_tool_result:image,answer:safe})
}
function literature(t,events,answer){
 // Keep only public bibliographic metadata and the visible final reply.
 const results=events.filter(e=>e.type==='tool/result').map(e=>e.data.message)
 const calls=events.filter(e=>e.type==='assistant/message').flatMap(e=>e.data.message?.content??[])
   .filter(p=>p.type==='tool-call'&&['web_search','web_fetch','verify_papers'].includes(p.name))
   .map(p=>{
      const r=results.find(x=>x.toolCallId===p.id)
      const text=messageText(r)
      const domains=[...new Set(Array.from(text.matchAll(/https?:\/\/([\w.-]+)/gi),m=>m[1]))].slice(0,14)
      return {tool:p.name,success:!!r&&!r.isError,domains}
   })
 const checked=[...new Map((t.checks??[]).map(x=>[x.doi,x])).values()]
 const safe=answer.replace(/sk-[\w-]{10,}/g,'[已隐藏]').replace(/(https?:\/\/[^\s)?>]+)\?[^\s)>]+/g,'$1')
 save(join(t.dir,'Results','Literature.json'),{answer:safe,calls,checked})
 // The shorter question leaves retrieval up to the assistant. Record it without requiring it.
}
async function maxEffort(t,a){
 await bring(t,'chat')
 status(t,'effort','在 Harness 中切换到 Max。')
 const ack=join(t.dir,'state','max.json')
 for(let k=0;k<300;k++){
   if(existsSync(ack)&&read(ack).selected&&a.model.current()?.reasoningEffort==='max'){
     status(t,'max','推理等级为 Max。')
     await pause(t,1600*t.pace)
     return
   }
   await pause(t,100)
 }
 throw Error('当前会话没有切换到 Max。')
}
// Advance only after this exact response has passed the visible composer.
async function waitForReadThrough(t,turn){
 const receipt=join(t.dir,'state','read-'+turn+'.json')
 for(;;){
   check(t)
   if(existsSync(receipt)){
     const ack=read(receipt)
     if(ack.turn!==turn||!ack.startVisible||!ack.endVisible)throw Error('未确认回答首尾的显示位置。')
     return
   }
   await pause(t,125)
 }
}
async function direct(t,a){
 status(t,'running','会话已连接。即将发送第一条演示请求。')
 await pause(t,1100)
 if(t.prompts.length!==labels.length)throw Error('本场需要七条请求。')
 const trace=[]
 for(t.index=0;t.index<labels.length;t.index++){
   check(t)
   if(t.index>0){
     status(t,'opening','开始下一段。')
     await pause(t,700*t.pace)
   }
   if(t.index===4){
     await maxEffort(t,a)
     await bring(t,'matlab')
     status(t,'marking','在 WTC 图上依次点选 A、B 两处。')
     const v=await bridgeCall(t,{action:'movie_mark',job:t.job})
     verifyClicks(t,v)
     if(v.tip_modes?.length!==2||JSON.stringify(v.targets_ka_kyr)!=='[[1000,128],[1250,41]]')
         throw Error('两处目标和现场读数未全部就绪。')
     t.selection={analysis_id:t.job,points:v.points,targets_ka_kyr:v.targets_ka_kyr,tip_modes:v.tip_modes}
     save(join(t.dir,'Results','Clicks.json'),t.selection)
     status(t,'marked','两处标记已落在当前 WTC 图上。')
   }
   await bring(t,'chat')
   await pause(t,850*t.pace)
   t.task=null
   t.active=workspaceAction(t)
   check(t)
   if(!t.bound()||a.status!=='idle'||pending(a))throw Error('演示会话已有其他消息，已停止自动发送。')
   const i=t.index
   if(i>=4&&a.model.current()?.reasoningEffort!=='max')throw Error('Max 未保留。')
   status(t,'running',String(i+1)+'/7  '+labels[i])
   const before=await sendThroughComposer(t,a,t.prompts[i])
   if(i===6)status(t,'summarizing','等待 DeepSeek 回答。')
   await a.whenIdle()
   check(t)
   settled(a,before)
   if(i<6&&!t.task)throw Error('模型没有调用当前分析工具。')
   if(t.task)await t.task
   if(t.active==='analysis'&&!t.figure)throw Error('当前分析尚未执行。')
   t.active=null
   const events=a.session.snapshotEvents(before)
   const reply=events.filter(e=>e.type==='assistant/message').at(-1)?.data?.message
   const answer=messageText(reply)
   if(!answer)throw Error('本轮没有可展示的回复。')
   const header=a.session.requestHeader()?.config
   const effort=header?.reasoningEffort??a.model.current()?.reasoningEffort??'high'
   const safe=answer.replace(/https?:\/\/\S+/g,'[链接]').replace(/sk-[\w-]{10,}/g,'[已隐藏]').replace(/<\/Users\/[^>\n]*>/g,'[附件]')
   trace.push({round:i+1,model:String(reply?.source?.model??'').slice(0,70),effort,
      selected:a.model.current()?.reasoningEffort??'default',prompt:t.prompts[i],answer:i===6?'See Literature.json':safe})
   save(join(t.dir,'Results','Turns.json'),trace)
   if(i>=4&&effort!=='max')throw Error('本轮实际推理等级不符合预期。')
   if(i===0)status(t,'preview','在聊天中展示原始曲线。')
   if(i===1){
     save(join(t.dir,'Results','Sampling.json'),{...t.checked,answer:safe})
     status(t,'suggestion','等待选择采样间隔。')
   }
   if(i===2)status(t,'configured','已预填参数，等待用户修改。')
   if(i>=3&&i<=5){
     recordReading(t,a,before)
     status(t,['explained','answered','styled'][i-3],'本轮回复已完成。')
   }
   if(i===6){
     literature(t,events,answer)
     status(t,'summarized','分步回答已显示。')
   }
   note(t,'Completed turn '+(i+1))
   await waitForReadThrough(t,i+1)
   if(i===2){
     await bring(t,'matlab')
     status(t,'editing','修改参数，不点击运行。')
     const receipt=await bridgeCall(t,{action:'movie_edit',job:t.job})
     if(receipt.manual_callback!==false||receipt.computed!==false||receipt.job!==t.job)
       throw Error('第三轮必须保持待确认状态。')
     t.pending=receipt
     save(join(t.dir,'Results','Pending.json'),receipt)
     await bring(t,'chat')
     status(t,'back','参数窗保留，等待对话确认。')
     await pause(t,1800*t.pace)
   }
 }
 finish(t)
}
export async function apply(ctx,config){
 const base=config.demoRoot, state=join(base,'state'), live=join(state,'listeners')
 mkdirSync(live,{recursive:true})
 const connections=new Map()
 // A blank session can be re-used when its preset changes. Check the active
 // composition too, rather than relying on the original agent/created event.
 function belongs(a){
   try{
     const reg=a.ctx?.get?.('agentPresets')??ctx.get('agentPresets')
     return reg?.composedPreset(a.ctx)==='acycle-workspace'
   }catch{return false}
 }
 function fresh(a){
   return !a.session.header?.isSeeded && !a.session.inheritedEventCount &&
     !a.session.snapshotEvents().some(e=>e.type==='turn/start'||e.type==='user/message')
 }
 function discover(){
   try{
     for(const a of ctx.agents.list()){
       if(!belongs(a)||a.status!=='idle'||connections.has(owner(a)))continue
       if(fresh(a))connect(a)
     }
   }catch{/* An on-demand ready call still binds via its scoped tool. */}
 }
 const scan=setInterval(discover,1600)
 scan.unref?.()
 function connect(a,explicit=false){
   if(!a||!a.id||typeof a.whenIdle!=='function')return
   const id=owner(a)
   let c=connections.get(id)
   if(c){
     if(explicit&&!c.take)c.chosen=Date.now()
     return c
   }
   const hello=join(live,id+'.json')
   c={id,a,hello,chosen:explicit?Date.now():0,created:Date.now(),take:null,invalid:false}
   connections.set(id,c)
   c.off=ctx.acycleKeyboard.bind(String(a.session.id??a.id),(client,op,nonce)=>exchange(c,client,op,nonce))
   function step(){
     if(ctx.agents.get(a.id)!==a&&owner(ctx.agents.get(a.id)??{})!==id){dispose(c);return}
     if(!belongs(a)){dispose(c);return}
     if(c.take){
       const t=c.take
       if(!t.finished&&(existsSync(join(t.dir,'state','STOP'))||Date.now()>t.expires))
         finish(t,Error('本次自动运行已停止或超时。'))
       return
     }
     if(c.invalid||a.status!=='idle'||pending(a)||Date.now()-Math.max(c.chosen,c.created)>1800000){
       rmSync(hello,{force:true});return
     }
     save(hello,{id,chosen:c.chosen,created:c.created,at:Date.now(),ui:c.ui||0,empty:!!c.empty})
     const go=join(state,'start.json')
     if(!existsSync(go))return
     const job=read(go)
     if(job.id!==id||job.issued<c.created||job.deadline<Date.now()||
        !/^take-[0-9]{8}-[0-9]{6}-[0-9a-f]{8}$/.test(job.name))return
     if(!c.chosen&&!fresh(a)){c.invalid=true;return}
     const dir=join(base,'Takes',job.name)
     if(existsSync(join(dir,'state','STOP')))return
     const shot=read(join(dir,'shot.json'))
     const takeCfg=read(join(dir,'state','settings.json'))
     if(takeCfg.root!==dir||takeCfg.workspace!==join(dir,'workspace')||takeCfg.python!==config.python)return
     writeFileSync(join(dir,'state','claimed'),id,{flag:'wx',mode:0o600})
     rmSync(hello,{force:true})
     const t=c.take={id,dir,bound:()=>belongs(a)&&owner(ctx.agents.get(a.id)??{})===id,index:0,ms:shot.typing_ms,pace:shot.pace,
       app:takeCfg.app,prompts:shot.prompts,expires:job.expires,cancel:new AbortController(),finished:false,
       cfg:{...config,demoRoot:dir,workspace:takeCfg.workspace}}
     direct(t,a).catch(e=>finish(t,e))
   }
   c.timer=setInterval(()=>{try{step()}catch(err){if(c.take&&!c.take.finished)finish(c.take,err)}},650)
   c.timer.unref?.()
   return c
 }
 function dispose(c){
   clearInterval(c.timer);c.off?.();rmSync(c.hello,{force:true})
   if(c.take&&!c.take.finished)finish(c.take,Error('录制会话已关闭。'))
   connections.delete(c.id)
 }
 ctx.on('agent/created',({agent,source})=>{
   if(source==='startup'&&belongs(agent)&&fresh(agent))connect(agent)
 })
 ctx.on('agent/disposed',({agent})=>{const c=connections.get(owner(agent));if(c)dispose(c)})
 ctx.on('agent/inbox/inserted',({agent,message})=>{
   const c=connections.get(owner(agent))
   if(!c||message.source?.kind!=='user')return
   if(c.take){
     const t=c.take
     if(t.finished||message.id===t.outbound)return
     if(t.typing?.ready&&!t.outbound&&messageText(message)===t.typing.text){t.outbound=message.id;return}
     finish(t,Error('你已接管会话，录制脚本停止发送。'))
   }else{
     const text=message.content?.filter(x=>x.type==='text').map(x=>x.text).join('').trim()
     if(text==='准备'){c.chosen=Date.now();c.invalid=false}
     else c.invalid=true
   }
 })
 ctx.on('dispose',()=>{clearInterval(scan);for(const c of connections.values())dispose(c)})
 // No script, turn labels, later actions, or response templates enter the model context.
 function current(agent){
   if(!agent)return null
   const t=connections.get(owner(agent))?.take
   return t&&!t.finished&&t.active&&(t.typing?.ready||t.outbound)?t:null
 }
 registerPapers(ctx,current,status)
 registerWorkspace(ctx,current,(t,exec,action,args)=>work(t,ctx,exec,action,args),renderResult)
 ctx.tools.register({name:'acycle_connect',description:'连接当前会话的 Acycle 工作区。',
   parameters:{type:'object',additionalProperties:false,properties:{}},
   output:{schema:{type:'object',additionalProperties:true},render:renderResult},
   async execute(_args,exec){
     if(!belongs(exec.agent))throw Error('无法连接该工作区。')
     const c=connect(exec.agent,true)
     if(!c||c.take)throw Error('当前连接不可用。')
     c.invalid=false
     return {connected:true}
   }
 },{when:({agent})=>{
   const c=agent&&connections.get(owner(agent))
   return !!(c?.chosen&&!c.take)
 }})
}
