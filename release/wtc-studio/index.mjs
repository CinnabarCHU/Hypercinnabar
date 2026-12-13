/** Scoped DeepSeek Harness plugin for one explicitly started, three-message take. */
import {createHash,randomUUID} from 'node:crypto'
import {existsSync,mkdirSync,readFileSync,writeFileSync,renameSync,rmSync,copyFileSync,appendFileSync} from 'node:fs'
import {join} from 'node:path'
import {setTimeout as sleep} from 'node:timers/promises'
import {attachOutputs,deliveryConfig,renderResult} from './attachments.mjs'
import {bridge} from './transport.mjs'
export const name='acycle-wtc-live'
export const inject=['tools','systemPrompt','userQuestions','agents','wtcLiveKeyboard']
const read=p=>JSON.parse(readFileSync(p,'utf8'))
function save(path,obj){
 const tmp=path+'.'+randomUUID()+'.tmp'
 writeFileSync(tmp,JSON.stringify(obj),{mode:0o600})
 renameSync(tmp,path)
}
const digest=v=>createHash('sha256').update(v).digest('hex')
const owner=a=>digest(String(a.session?.id??a.id))
const actions=['examples','run','interpret']
const labels=['调取样例并对齐','参数确认与运算','阅读原图与解释']
const prompt=[
 '你是 Acycle WTC LIVE 的科研助手。三次请求通过会话的输入框发送。每次按委托调用 acycle_wtc_demo 一次，基于本轮实际返回作答并结束本轮，不要预演下一轮。只对“准备”用 ready。',
 '取样例和对齐用 examples，回答来源、区间和处理方法。打开参数并计算用 run，脚本在真实参数窗触发 Run by myself 回调，返回后保留 presentation.display_markdown 原图和附件，简述实际使用的参数，本轮不提前解读。',
 '要求读图用 interpret，工具会重取同一次分析的图片和按频带汇总的统计值。根据原图识别结构，用数据核对。若未收到可读的图片则披露，仅按数值解读。不要重新运算、选点、改图或反问。',
 '注意年龄向右变老，讨论演化时由右向左读。XWT 和 WTC 的颜色及显著性各自独立。黑线为逐点 95% 等值线，淡色边缘需避开。汇总的占比是影响锥内时频格点比例，不能当作时间比例或全图显著性。LR04 年代含天文调谐，避免独立因果推断。',
 '请用简洁中文，前两轮每轮两句以内，读图分三四个短段，不超过 260 个汉字。不要显示路径、参数键名、日志或措辞模板，不输出推理草稿。'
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
 const message=err?(err.message||String(err)):'三轮完成。所有结果已保存在本次目录。'
 if(err)save(join(t.dir,'state','STOP'),{at:Date.now()})
 status(t,err?'failed':'done',message)
}
async function bridgeCall(t,opts,signal){
 check(t)
 const out=await bridge(t.cfg,{...opts,_owner:t.id},signal??t.cancel.signal)
 check(t)
 return out
}
// Only the questions owned by this plugin can time out to the script.
// No permissions, provider prompts or unrelated dialogs are answered.
async function cue(t,ctx,exec,title,description,seconds){
 const timer=new AbortController()
 const signal=AbortSignal.any([exec.signal,t.cancel.signal,timer.signal])
 const q={id:'rec_choice',header:title,question:description,
   options:[{label:'继续',description:'执行事先选定的录制步骤'},{label:'停止演示',description:'不再发送下一条演示请求'}]}
 let timeout
 try{
   const answer=Promise.resolve().then(()=>ctx.userQuestions.ask({questions:[q],agent:exec.agent,signal}))
   const reply=await Promise.race([answer,new Promise(resolve=>{timeout=setTimeout(()=>resolve('auto'),seconds*1000)})])
   if(reply!=='auto' && reply?.answers?.[0]?.selected?.[0]!=='继续')throw Error('已在录制提示中停止。')
 }catch(err){
   if(err.code!=='NO_PROVIDER')throw err
   await pause(t,seconds*1000)
 }finally{clearTimeout(timeout);timer.abort()}
 exec.signal.throwIfAborted()
 check(t)
}
function snapshot(t,v,base){
 const dir=join(t.dir,'Results')
 mkdirSync(dir,{recursive:true})
 for(const k of ['png','svg','csv','mat']){
   const f=v.artifacts?.[k]
   if(f)copyFileSync(f,join(dir,base+'.'+k))
 }
 save(join(dir,base+'.json'),{action:v.action,analysis_id:v.analysis_id,review:v.review,
   parameters:v.parameters,points:v.points,median_R2:v.median_R2,coverage95:v.coverage95,
   time_order:v.time_order,changes:v.R2_change_youngest_minus_oldest,control_source:v.control_source})
}
async function work(t,ctx,exec){
 const signal=AbortSignal.any([exec.signal,t.cancel.signal])
 const call=opts=>bridgeCall(t,opts,signal)
 const dataset='lr04_etp'
 if(t.index===0){
   await bring(t,'matlab')
   const v=await call({action:'prepare',dataset,_choice:'auto',show_workspace:true})
   if(v.stage!=='ready'||!v.workspace_display?.refreshed||!v.workspace_display.etp_visible||
      !v.workspace_display.matched_visible||v.record?.rows!==2001||v.source?.lr04_clipped_rows!==1251)
      throw Error('Acycle 样例、工作区和对齐网格未通过核验。')
   save(join(t.dir,'source.json'),v.source)
   await pause(t,3200*t.pace)
   await bring(t,'chat')
   return {dataset,source:v.source,inputs:v.record.files,preparation:v.proposal,stage:'aligned'}
 }
 if(t.index===1){
   await cue(t,ctx,exec,'小波相干 · 参数确认','LR04 × La04 ETP，0–2000 ka，间距 1 kyr。3 秒后打开 Acycle 参数窗。',3)
   await bring(t,'matlab')
   const review=await call({action:'run',dataset,_choice:'auto',review:true,show_result:true})
   if(review.stage!=='awaiting_review'||review.computed||!review.review_id)throw Error('没有收到本次参数窗口。')
   t.job=review.review_id
   await pause(t,1800*t.pace)
   await bring(t,'matlab')
   status(t,'working','在参数窗输入 500、8 和 0.65，等待 MATLAB 完成。')
   const confirmation=await call({action:'movie_edit',job:t.job})
   if(!confirmation.manual_callback||confirmation.job!==t.job)throw Error('按钮回执与当前分析不一致。')
   const v=await call({action:'collect',_review_id:t.job})
   if(v.analysis_id!==t.job||v.n!==2001||v.parameters?.monte_carlo!==500||
      v.parameters?.min_period!==8||v.parameters?.max_period!==128||v.parameters?.phase_threshold!==.65||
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
     n:v.n,selection_count:0,presentation:delivered.presentation,review:v.review}
 }
 if(t.index===2&&t.figure){
   const path=join(t.dir,'Results','01_WTC.png')
   if(!t.job||digest(readFileSync(path))!==t.figure.sha256)throw Error('图像已改变。')
   status(t,'working','读入同次计算的首张原图和影响锥内的分带统计。')
   return {action:'interpret',analysis_id:t.job,figure_attachment:t.figure.image,sha256:t.figure.sha256,
     summary:t.figure.summary,age_axis:'0–2000 ka, older on the right',series:['LR04','La04 ETP'],
     note:'Same unmarked analysis. Contours show pointwise 95% thresholds. Exclude pale edge areas. No new computation.'}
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
 const id=t.figure.image.attachmentId
 const matchingImage=v=>{
    if(!v||typeof v!=='object')return false
    if(v.type==='image'&&v.attachment?.attachmentId===id&&!v.offloaded)return true
    return Object.values(v).some(matchingImage)
 }
 const image=events.some(e=>e.type==='tool/result'&&matchingImage(e.data))
 const safe=answer.replace(/https?:\/\/\S+/g,'[链接]').replace(/sk-[\w-]{10,}/g,'[已隐藏]')
 save(join(t.dir,'Results','Reading.json'),{analysis_id:t.job,model:model.slice(0,70),image_sha256:t.figure.sha256,
    image_in_tool_result:image,answer:safe})
}
async function direct(t,a){
 status(t,'running','会话已连接。即将发送第一条演示请求。')
 await pause(t,1100)
 if(t.prompts.length!==3)throw Error('本场只接受三轮请求。')
 for(t.index=0;t.index<actions.length;t.index++){
   check(t)
   await bring(t,'chat')
   await pause(t,850*t.pace)
   t.task=null
   for(let attempt=0;attempt<2;attempt++){
     check(t)
     if(!t.bound()||a.status!=='idle'||pending(a))throw Error('演示会话已有其他消息，已停止自动发送。')
     const msg=attempt===0?t.prompts[t.index]:'请现在调用一次 acycle_wtc_demo，执行 '+actions[t.index]+'，等工具返回后再回答。'
     status(t,'running',String(t.index+1)+'/3  '+labels[t.index]+(attempt?'（补发工具提示）':''))
     const before=await sendThroughComposer(t,a,msg)
     await a.whenIdle()
     check(t)
     settled(a,before)
     if(t.task){
       await t.task
       if(t.index===2)recordReading(t,a,before)
       note(t,'Completed turn '+(t.index+1));break
     }
     if(attempt)throw Error('模型没有调用请求的工具，已停止。')
   }
   if(t.index<2)await pause(t,1000*t.gap)
 }
 status(t,'working','停在首张合并图与读图回答，保留全部未标记数据。')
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
 ctx.tools.register({name:'acycle_wtc_demo',description:'Acycle WTC LIVE 会话专用。按当前问题选择 examples 调取样例并对齐、run 运行 WTC、interpret 读入刚才的图和时频统计。空闲时 ready 表示选择这条会话。',parameters:schema,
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
