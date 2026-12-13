/** Scoped DeepSeek Harness plugin for one explicitly started, six-message take. */
import {createHash,randomUUID} from 'node:crypto'
import {existsSync,mkdirSync,readFileSync,writeFileSync,renameSync,rmSync,copyFileSync,appendFileSync} from 'node:fs'
import {join} from 'node:path'
import {setTimeout as sleep} from 'node:timers/promises'
import {attachOutputs,deliveryConfig,renderResult} from './attachments.mjs'
import {bridge} from './transport.mjs'
export const name='acycle-wtc-live'
export const inject=['tools','systemPrompt','agents','wtcLiveKeyboard']
const read=p=>JSON.parse(readFileSync(p,'utf8'))
function save(path,obj){
 const tmp=path+'.'+randomUUID()+'.tmp'
 writeFileSync(tmp,JSON.stringify(obj),{mode:0o600})
 renameSync(tmp,path)
}
const digest=v=>createHash('sha256').update(v).digest('hex')
const owner=a=>digest(String(a.session?.id??a.id))
const actions=['examples','check','run','interpret','points','restyle']
const labels=['截取样例并显示原始曲线','检查 WTC 输入','按确认的间隔对齐并运行','解读两幅谱图','解读 A 与 B','更新配色和相位箭头']
const prompt=[
 '你是 Acycle WTC LIVE 的科研助手。每次按当前请求调用 acycle_wtc_demo 一次，再根据工具返回用中文回答。每轮独立结束，不预演下一步。仅对“准备”用 ready。',
 '读取和展示样例时用 examples。简述区间和各自样本量，说明两条曲线共用年龄轴、仍按原始采样。将 presentation.display_markdown 中的图片作为独立一段放在回答末尾，确保可以在聊天里直接看到曲线。',
 '第一次收到做 WTC 的要求时调用 check，检查原始采样。若返回 needs_interval，说明实际间距及为何必须先统一网格，说明默认的插值方法和间隔，最后用一句自然的问句请用户确认间隔。等用户回答再执行。',
 '只有用户指定了插值间隔才用 run。工具会按本轮确认的间隔处理原始序列并打开参数窗，录制脚本在参数窗执行手动调整和 Run by myself 回调。结果返回后简述实际间隔、样本数和周期范围，保留 presentation.display_markdown 中的结果图和附件。等用户问到时再解读。',
 '用户问两张图合起来说明什么时调用 interpret。面向第一次看这种图的人，用白话讲清中间的共同功率 XWT 和下方的相干 WTC 各能说明什么，结合一两处实际结构说明共同的科学含义。先讲全图能直接支持的总体结论，不展开事件定年。不要堆砌数字。',
 '用户追问图中标记时调用 points。工具提供当前图、实际读数、同龄邻近频率与频带统计。先核实提问中的观察，区分单个落点与整条频带。再考虑这段年龄范围内有什么值得研究的科学问题。可以提出有依据的解释或假设，区分证据和推测，避免把视觉边界当成精确定年。',
 '两次解释只回文字，各两三个短段，不重复附图。若没有收到可读的图，请说明只用了统计。年龄向右变老，两幅图的色标各自独立。黑线是逐点 95% 等值线，浅色边缘须谨慎。比例以有效时频格点为分母。相干无法单独证明因果关系，LR04 年代用过天文调谐。',
 '用户要求调整配色与箭头时用 restyle，保留结果图和附件。依据实际修改简述效果，并提醒读者如何看待低相干区箭头。',
 '前三轮和改图回复各用两三句，两次科学解释每次不超过 230 个汉字。请用简明中文，正文不展示路径、键名、日志或推理草稿。'
].join('\n')
const schema={type:'object',additionalProperties:false,properties:{action:{type:'string',enum:['ready',...actions],description:'按当前请求选择。每一轮只执行一次。'}}}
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
 const message=err?(err.message||String(err)):'六轮完成。所有结果已保存在本次目录。'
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
function verifyClicks(t,v){
 const targets=[[1000,128],[1250,41]]
 if(v.analysis_id!==t.job||v.selection_count!==2||v.points?.length!==2||
    targets.some(([x,y],k)=>{
      const p=v.points[k]
      return p.id!=='AB'[k]||Math.abs(p.age_ka-x)>2||Math.abs(Math.log2(p.period_kyr/y))>.05001||
        !Number.isFinite(p.R2)||!Number.isFinite(p.at_100?.R2)||!Number.isFinite(p.xwt_ratio95)
    }))throw Error('当前选点与本次图像不匹配。')
 if(t.selection&&v.points.some((p,i)=>['age_ka','period_kyr','R2','phase_deg','ratio95','xwt_ratio95'].some(k=>p[k]!==t.selection.points[i][k])))
    throw Error('选点读数在导出中发生变化。')
}
async function work(t,ctx,exec){
 const signal=AbortSignal.any([exec.signal,t.cancel.signal])
 const call=opts=>bridgeCall(t,opts,signal)
 const dataset='lr04_etp'
 if(t.index===0){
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
     original_rows:v.native.rows,shared_age_axis:true,resampled:false,presentation:delivered.presentation}
 }
 if(t.index===1){
   const v=await call({action:'run',dataset})
   if(!t.native||v.stage!=='needs_interval'||v.default_kyr!==1||v.computed||v.resampled||
      v.native.hashes.join()!==t.native.hashes.join())throw Error('采样检查失败。')
   t.checked={action:'check',stage:v.stage,LR04_kyr:v.native.intervals_kyr[0],ETP_kyr:v.native.intervals_kyr[1],
     computed:false,resampled:false,reason:v.reason,default_kyr:v.default_kyr,proposal:v.proposal}
   return t.checked
 }
 if(t.index===2){
   const requested=Number(t.confirmedText?.match(/(\d+)\s*kyr\b/i)?.[1])
   if(!t.checked||requested!==4)throw Error('本场须先在会话中确认 4 kyr 的间隔。')
   status(t,'resampling','按本轮确认的间隔从原始样例生成共同网格。')
   await bring(t,'matlab')
   const review=await call({action:'run',dataset,step_kyr:requested,min_period:16,max_period:128,review:true,show_result:true})
   const prep=review.preparation
   if(prep?.source?.step_kyr!==requested||prep.record?.rows!==501||!prep.workspace_display?.matched_visible||
       review.current?.max_period!==128)throw Error('参数窗与确认的输入不符。')
   save(join(t.dir,'source.json'),prep.source)
   if(review.stage!=='awaiting_review'||review.computed||!review.review_id)throw Error('没有收到本次参数窗口。')
   t.job=review.review_id
   status(t,'review','确认 Acycle 参数。')
   await pause(t,1800*t.pace)
   await bring(t,'matlab')
   status(t,'working','在参数窗输入 500、8、256 和 0.65，等待 MATLAB 完成。')
   const confirmation=await call({action:'movie_edit',job:t.job})
   if(!confirmation.manual_callback||confirmation.job!==t.job)throw Error('按钮回执与当前分析不一致。')
   const v=await call({action:'collect',_review_id:t.job})
   if(v.analysis_id!==t.job||v.n!==501||v.step_kyr!==requested||v.parameters?.monte_carlo!==500||
      v.parameters?.min_period!==8||v.parameters?.max_period!==256||v.parameters?.phase_threshold!==.65||
      v.selection_count!==0||v.spectral_summary?.bands?.length!==21||!v.artifacts?.svg)
      throw Error('本次参数、频带摘要或运算结果未通过核验。')
   snapshot(t,v,'01_WTC')
   save(join(t.dir,'Results','Bands.json'),v.spectral_summary)
   await pause(t,2500*t.pace)
   await bring(t,'chat')
   const delivered=await attachOutputs(ctx,v,t.cfg.workspace,exec,deliveryConfig(t.cfg))
   const image=delivered.presentation?.images?.[0]
   if(!image?.attachment || image.original_sha256!==digest(readFileSync(join(t.dir,'Results','01_WTC.png'))))
       throw Error('首张图与聊天附件不匹配。')
   t.figure={image:image.attachment,sha256:image.original_sha256,summary:v.spectral_summary}
   return {analysis_id:v.analysis_id,parameters:v.parameters,series:[v.series_1,v.series_2],
     n:v.n,step_kyr:requested,preparation:prep.source.procedure,presentation:delivered.presentation,changes:v.review.human_changes}
 }
 if(t.index===3&&t.figure){
   const path=join(t.dir,'Results','01_WTC.png')
   if(!t.job||digest(readFileSync(path))!==t.figure.sha256)throw Error('图像已改变。')
   status(t,'working','读入同次计算的首张原图和影响锥内的分带统计。')
   return {action:'interpret',analysis_id:t.job,figure_attachment:t.figure.image,sha256:t.figure.sha256,
     summary:t.figure.summary,age_axis:'0–2000 ka, older on the right',series:['LR04','La04 ETP'],
     note:'XWT is log2 normalized shared power. WTC is squared coherence. Each plot has its own pointwise 95% contour. Avoid pale edges. Age spacing 4 kyr.'}
 }
 if(t.index===4&&t.selection){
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
     note:'Clicks on WTC snap to the nearest age and log-period. at_100 is a separate readout at the scale nearest 100 kyr at that age. Local bands use valid cells within 20 kyr either side. ratio95 > 1 crosses the pointwise threshold. Two indicators in one plot are not independent evidence for a cause.'}
 }
 if(t.index===5&&t.picked){
   status(t,'styling','更新两幅图的配色、等值线和相位显示。')
   await bring(t,'matlab')
   const v=await call({action:'restyle',palette:'turbo',significance:false,arrows:true,full_phase:true,
       phase_threshold:0,coi:true,show_result:true})
   verifyClicks(t,v)
   const p=v.parameters
   if(!p.full_phase||p.significance||!p.arrows||p.phase_threshold!==0||!p.coi||p.palette!=='turbo'||
      p.min_period!==8||p.max_period!==256||!v.display_checks?.wtc?.drawn||!v.display_checks?.xwt?.drawn)
      throw Error('全图相位或显示参数未通过核验。')
   const shown=await call({action:'movie_show',job:t.job})
   if(!shown.verified||shown.job!==t.job)throw Error('原始矩阵或标记发生变化。')
   snapshot(t,v,'03_Turbo')
   status(t,'repainted','已核对原始矩阵、全图相位箭头和两处标记。')
   await pause(t,2500*t.pace)
   await bring(t,'chat')
   const out=await attachOutputs(ctx,v,t.cfg.workspace,exec,deliveryConfig(t.cfg))
   const rec=out.presentation?.images?.[0]
   if(!rec?.attachment||rec.original_sha256!==digest(readFileSync(join(t.dir,'Results','03_Turbo.png'))))
       throw Error('最终图与聊天附件不一致。')
   t.finalFigure={image:rec.attachment,sha256:rec.original_sha256}
   return {action:'restyle',analysis_id:t.job,presentation:out.presentation,
      colormap:p.palette,show_95_contours:p.significance,coi_shading:p.coi,markers:'A, B',
      phase_arrows:'Across both scalograms, regular display spacing, no significance or coherence mask.',
      unchanged:'Same original matrices, age limits, period limits and point readouts.'}
 }
 throw Error('本场没有下一步。')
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
      if(t.index===2 && text===t.prompts[t.index])t.confirmedText=messageText(user.data)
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
async function direct(t,a){
 status(t,'running','会话已连接。即将发送第一条演示请求。')
 await pause(t,1100)
 if(t.prompts.length!==actions.length)throw Error('本场需要六条请求。')
 for(t.index=0;t.index<actions.length;t.index++){
   check(t)
   if(t.index===4){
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
   for(let attempt=0;attempt<2;attempt++){
     check(t)
     if(!t.bound()||a.status!=='idle'||pending(a))throw Error('演示会话已有其他消息，已停止自动发送。')
     const msg=attempt===0?t.prompts[t.index]:'请现在调用一次 acycle_wtc_demo，执行 '+actions[t.index]+'，等工具返回后再回答。'
     status(t,'running',String(t.index+1)+'/6  '+labels[t.index]+(attempt?'（补发工具提示）':''))
     const before=await sendThroughComposer(t,a,msg)
     await a.whenIdle()
     check(t)
     settled(a,before)
     if(t.task){
       await t.task
       if(t.index===0)status(t,'preview','在聊天中展示原始曲线。')
       if(t.index===1){
         const reply=a.session.snapshotEvents(before).filter(e=>e.type==='assistant/message').at(-1)?.data?.message
         const answer=messageText(reply)
         if(!answer)throw Error('未收到采样建议。')
         save(join(t.dir,'Results','Sampling.json'),{...t.checked,
           answer:answer.replace(/https?:\/\/\S+/g,'[链接]').replace(/sk-[\w-]{10,}/g,'[已隐藏]')})
         status(t,'suggestion','等待选择采样间隔。')
       }
       if(t.index>=3){
         recordReading(t,a,before)
         status(t,['explained','answered','styled'][t.index-3],'本轮回复已完成。')
       }
       note(t,'Completed turn '+(t.index+1));break
     }
     if(attempt)throw Error('模型没有调用请求的工具，已停止。')
   }
   if(t.index<actions.length-1)await pause(t,1000*(t.index>=3?12:t.gap+(t.index<2?2:0)))
 }
 status(t,'holding','展示完整相位场和两处标记。')
 await pause(t,1000*t.hold)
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
     return reg?.composedPreset(a.ctx)==='acycle-wtc-live'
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
 ctx.systemPrompt.section({name:'wtclive2:protocol',order:3200,text:prompt,interpolate:false})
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
   c.off=ctx.wtcLiveKeyboard.bind(String(a.session.id??a.id),(client,op,nonce)=>exchange(c,client,op,nonce))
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
     const t=c.take={id,dir,bound:()=>belongs(a)&&owner(ctx.agents.get(a.id)??{})===id,index:0,ms:shot.typing_ms,pace:shot.pace,gap:shot.between_replies_seconds,hold:shot.final_hold_seconds,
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
 ctx.tools.register({name:'acycle_wtc_demo',description:'Acycle WTC LIVE 会话专用。按当前问题选择 examples 展示原始样例、check 首次请求 WTC 时检查采样、run 确认间隔后运行 WTC、interpret 合并解读两图、points 读取两处标记并回答追问、restyle 改配色和箭头。空闲时 ready 表示选择这条会话。',parameters:schema,
   output:{schema:{type:'object',additionalProperties:true},render:renderResult},
   async execute(args,exec){
     const c=connections.get(owner(exec.agent))
     if(!c?.take){
       if(args.action==='ready'){
         if(!belongs(exec.agent))return {stage:'idle',message:'请选择 Acycle WTC LIVE 预设。'}
         const r=connect(exec.agent,true)
         if(!r)throw Error('没有找到当前会话。')
         r.invalid=false
         return {stage:'ready',message:'录制会话已就绪。双击 Play.command 或 Record.command 后等待即可。'}
       }
       return {stage:'idle',message:'请在本机启动 Play.command 或 Record.command。'}
     }
     const t=c.take
     if(t.finished)return {stage:'ended',message:'本次已结束，重新录制请新建 Acycle WTC LIVE 会话。'}
     check(t)
     if(args.action&&args.action!==actions[t.index])
       return {stage:'wrong_step',message:'当前只可调用 '+actions[t.index]+'。'}
     if(t.typing&&!t.typing.ready)return {stage:'not_sent'}
     if(!t.task){
       t.task=work(t,ctx,exec)
       t.task.catch(e=>finish(t,e))
     }
     return await t.task
   }
 })
}
