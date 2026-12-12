import {createInterface} from 'node:readline'
import {createHash,randomUUID} from 'node:crypto'
import {spawn} from 'node:child_process'
import {join} from 'node:path'
import {attachOutputs,deliveryConfig,renderResult} from './attachments.mjs'
export const name='acycle-wtc-demo6'
export const inject=['tools','systemPrompt','userQuestions']
export const prompt='You are Acycle Demo 6. For the original CIP Case 1 (26.38 m core / Signal_1.tif), use acycle_cip1, NOT the wavelet tool. State the source. Never retrieve published answers or use an assumed duration. Default to one comparison with the tool defaults. If asked to choose interactively set choose_period=true. Treat clocks as hypotheses. For a completed CIP run copy report_markdown exactly, then the attachment links. Do not add comparisons or advice. A and B are two time assignments of one identical depth peak. Never rank them by power. choose_period changes initial hypotheses; no clickable CIP plot. If paused stop. A discrepancy is not a hiatus. No absolute ages or 2.4 Myr extremes can be inferred from this comparison alone. Preserve presentation.display_markdown. For wavelets use acycle_wtc_demo. Default China cave vs LR04 is china_lr04. Use catalog to find, download to import NOAA, prepare for preprocessing only. This tool asks about preprocessing itself. If stage manual, paused or unavailable, explain and STOP. If user finished manual DATA preparation call resume with manual_files if supplied. For WTC call run (or resume for manual DATA). If asked to preview or show parameters BEFORE analysis, set review=true. When review=true, the tool asks a native question and simultaneously watches this one MATLAB form. The user may ignore the execution question and press Run by myself. A returned result is final; do not start a second run. Only event=user_cancelled means the user closed the form; desktop_disconnected is an unknown outcome. If stage manual_retry or manual_running, explain, never start another run, offer to collect. Activity notices describe earlier events: the final tool result overrides them. For user_completed explicitly say the user ran in MATLAB, mention any prior failed attempt briefly, report actual edits and never imply you ran it. No additional model call is needed to poll. If stage review_closed stop. At awaiting_review report input filenames, defaults, agent_changes and proposed settings, explain why, offer Run by myself in the open window or 我改好了 in chat (no Tab needed), STOP and wait. Do not issue any further calls in this turn. If the user already clicked Run by myself or asks to collect a manual result, use collect, NEVER run or resume; this does not recompute. If they ask to wait for the manual button, call wait. If they clicked points, use points directly. For results report executed_by and review.human_changes. While reviewing, use inspect for readback only. When user says 我改好了 or asks to execute the edited parameters, use execute, NOT run/resume. This reads live controls and closes only the form after success. Report review.human_changes, final parameters and returned image links. Use restyle/export on the live result. For any question about clicked points or letters call points (include_plot=true for marked SVG). If no points, ask for clicks on the MATLAB WTC heatmap. Do not invent readouts. Read the numeric matrix, COI, ratio95, phase and neighborhood. Only for WTC point requests follow point_guidance in the result. Reply in user language. Preserve presentation.display_markdown.'
export const description='Live Acycle WTC with optional parameter handoff. run review=true opens a form; user can run via the button and return the result in the same call. inspect reads edits. execute uses those edits. collect retrieves a completed manual run. wait listens for the manual button. points reads selections and nearby cells from the current MATLAB plot.'
export const schema={type:'object',additionalProperties:false,properties:{
 action:{type:'string',enum:['catalog','download','refresh','prepare','run','resume','inspect','execute','wait','collect','points','clear_points','restyle','export'],description:'Use run + review=true for a parameter preview. execute after GUI edits. collect after the user clicked Run by myself. wait only if requested. points to interpret user selections.'},
 review:{type:'boolean',description:'Stage an editable form. The user may run directly in MATLAB or return to chat. Do not follow with another tool call in this turn. Only on run/resume.'},
 show_result:{type:'boolean',description:'Keep WTC plot visible for clicks. Default true.'},
 include_plot:{type:'boolean',description:'For points: also attach the live marked plot.'},
 monte_carlo:{type:'integer',minimum:30,maximum:2000},scale_step:{type:'number',minimum:0.05,maximum:0.2},
 phase_threshold:{type:'number',minimum:0,maximum:1},padding:{type:'boolean'},
 dataset:{type:'string',enum:['china_lr04','china','lr04'],description:'china_lr04 (default): China caves vs LR04. china: China vs La04 precession. lr04: LR04 vs La04 obliquity.'},
 url:{type:'string',description:'NOAA 20450 URL from user, only for China. Omit if not provided.'},
 manual_files:{type:'array',items:{type:'string'},minItems:2,maxItems:2,description:'Only when resuming: two local basenames, cave first for china_lr04.'},
 show_workspace:{type:'boolean',description:'Open Acycle desktop to show imported files if it is closed.'},
 min_period:{type:'number',minimum:3,maximum:256,description:'Display period minimum in kyr'},
 max_period:{type:'number',minimum:3,maximum:256,description:'Display period maximum in kyr'},
 arrows:{type:'boolean',description:'Display phase arrows, default true'},
 coi:{type:'boolean',description:'Show edge-effect region, default true'},
 significance:{type:'boolean',description:'Show pointwise 95% contour, default true'},
 palette:{type:'string',enum:['parula','turbo','jet','gray','hot','cool']}
}}
function progressFor(exec,reviewId,onStart){
 let last=0
 return event=>{
   if(exec.signal.aborted || !event || !/^[0-9]{8}T[0-9]{6}Z-[a-f0-9]{12}$/.test(event.analysis_id)
      || (reviewId && reviewId!==event.analysis_id) || !Number.isSafeInteger(event.seq) || event.seq<=last)return
   const start=event.event==='user_started'
   if(!start && event.event!=='user_failed')return
   last=event.seq
   if(start)onStart?.()
   // Queue an attributed plugin notice for the nearest step, never wake an idle agent.
   const summary=start?'Acycle：用户已在参数窗启动计算。':'Acycle：本次手动执行未成功，参数窗可重试。'
   const text=summary+' '+event.analysis_id+' #'+event.seq+' ('+event.event+')。这是过程记录，以最终工具回执为准。'
   try{exec.agent?.inject?.({id:randomUUID(),role:'user',source:{kind:'acycle-wtc-activity',form:'notice',summary},content:[{type:'text',text}]})}
   catch{/* The tool result also carries the ordered history. */}
 }
}
function bridge(cfg,args,signal,progress){
 return new Promise((ok,bad)=>{
  const env=Object.fromEntries(Object.entries(process.env).filter(([k])=>/^(LANG|LANGUAGE|LC_ALL|LC_CTYPE|PATH|HOME|USER|LOGNAME|SHELL|TMPDIR|TMP|TEMP|DISPLAY|XAUTHORITY|MLM_LICENSE_FILE|LM_LICENSE_FILE|MATLAB_PREFDIR|MW_BATCH_LICENSING_ONLINE|__CF_USER_TEXT_ENCODING|XDG_RUNTIME_DIR|XDG_CONFIG_HOME|DBUS_SESSION_BUS_ADDRESS)$/.test(k)))
  const p=spawn(cfg.python,['-I',join(cfg.demoRoot,'demo.py')],{cwd:cfg.demoRoot,env,signal,stdio:['pipe','pipe',progress?'pipe':'ignore']})
  if(progress){
   args={...args,_stream:true}
   createInterface({input:p.stderr}).on('line',line=>{
     if(!signal.aborted&&line.startsWith('@activity ')){
       let row;try{row=JSON.parse(line.slice(10))}catch{return}
       progress(row)
     }
   })
  }
  let output=''
  p.on('error',bad);p.stdin.on('error',bad)
  p.stdout.setEncoding('utf8')
  p.stdout.on('data',b=>{output+=b;if(output.length>65536)p.kill()})
  p.on('close',code=>{
   let result;try{result=JSON.parse(output)}catch{return bad(new Error('Demo bridge failed. Run Check.command and inspect state/matlab-launch.log.'))}
   if(code||result.status!=='completed')return bad(new Error(result.message||'No WTC result'))
   ok(result)
  })
  p.stdin.end(JSON.stringify(args))
 })
}
async function ask(ctx,exec,plan){
 const auto='交给 DeepSeek 处理（推荐）',manual='我自己在 Acycle 中处理'
 const q={id:'prepare_wtc',header:'小波相干 · 数据准备',question:plan.proposal+' 这次由谁处理？',
  options:[{label:auto,description:'保留原始数据，并将处理后的文件写进当前 Acycle 工作区。'},{label:manual,description:'暂停，待我处理完数据后再继续。'}]}
 return askChoice(ctx,exec,q,auto,manual)
}
async function askRun(ctx,exec,v,signal){
 const chat='我改好后发消息',button='等我点 Run，自动收图'
 const p=v.proposed, d=v.defaults
 const q={id:'review_wtc',header:'小波相干 · 谁来执行？',
  question:`可不答题，在 Acycle 点 Run by myself。通过检查后撤题，算完自动收图；关窗取消。也可以回聊天讨论。周期 ${d.min_period}–${d.max_period} → ${p.min_period}–${p.max_period} kyr，MC ${p.monte_carlo} 对，箭头门槛 ${d.phase_threshold} → ${p.phase_threshold}。本轮最多等 10 分钟。`,
  options:[{label:chat,description:'先查看说明，改完告诉 DeepSeek「我改好了」。'},
   {label:button,description:'在 MATLAB 点击 Run by myself。此回合等待最多 10 分钟，完成后自动收图。'}]}
 // Do not use a timed question: that would leave a continued card after timeout.
 try{
   const reply=await ctx.userQuestions.ask({questions:[q],agent:exec.agent,signal})
   const a=reply.answers?.find(b=>b.id===q.id)
   if(a?.selected?.length!==1||a.custom?.trim())return 'paused'
   return a.selected[0]===button?'manual':a.selected[0]===chat?'chat':'paused'
 }catch(err){
   signal.throwIfAborted()
   return err.code==='NO_PROVIDER'?'unavailable':'paused'
 }
}
async function superviseReview(ctx,exec,config,v,owner){
 const life=new AbortController()
 const signal=AbortSignal.any([exec.signal,life.signal])
 const opts={_owner:owner,_review_id:v.review_id}
 // Only the existing, session-scoped receipt is watched. Neither arm starts a run.
 const card=new AbortController()
 const wait=bridge(config,{...opts,action:'wait'},signal,progressFor(exec,v.review_id,()=>card.abort()))
 const choice=askRun(ctx,exec,v,AbortSignal.any([signal,card.signal])).catch(err=>{
   if(card.signal.aborted && !signal.aborted)return 'manual'
   throw err
 })
 try{
   const first=await Promise.race([wait,choice])
   exec.signal.throwIfAborted()
   if(typeof first!=='string')return first
   if(first==='manual')return await wait
   life.abort()
   // A result written just before the answer can precede the next polling tick.
   if(first==='chat'){
     const now=await bridge(config,{...opts,action:'collect'},exec.signal)
     if(now.stage!=='awaiting_review')return now
   }
   return {...v,execution_choice:first,instruction:'已停止自动等待。说明参数并等用户发消息；若已自行点击 Run，使用 collect 取回原结果。'}
 }finally{
   life.abort()
   await Promise.allSettled([choice,wait])
 }
}
async function askChoice(ctx,exec,q,auto,manual){
 const callId='wtc-choice-'+Date.now(),args={questions:[q]}
 try{
   const r=typeof ctx.tools.setExecutor==='function'
    ?(await ctx.tools.execute({calls:[{type:'tool-call',id:callId,name:'ask_user_question',arguments:JSON.stringify(args)}],agent:exec.agent,signal:exec.signal,toolSet:exec.toolSet})).results[0].result
    :await ctx.tools.execute({callId,name:'ask_user_question',arguments:args,agent:exec.agent,parent:exec.token,rootCallId:exec.rootCallId,signal:exec.signal})
   if(r.isError)return 'unavailable'
   const answer=r.value?.answers?.find(x=>x.id===q.id)
   if(answer?.selected?.length!==1||answer.custom?.trim())return 'paused'
   return answer.selected[0]===auto?'auto':answer.selected[0]===manual?'manual':'paused'
 }catch(e){exec.signal.throwIfAborted();return 'unavailable'}
}

export const coreDescription='Original CIP Case 1 (not CIP 2.0): read the 26.38 m RGB core, measure Acycle MTM and compare two short-cycle assignments plus one long-cycle hypothesis. Compute floating ages from the top. No answer key.'
export const coreSchema={type:'object',additionalProperties:false,properties:{
 channel:{type:'string',enum:['luma','red','green','blue'],description:'Default luma from row medians.'},
 first_kyr:{type:'number',minimum:15,maximum:50,description:'Candidate A in kyr; default 23.'},
 second_kyr:{type:'number',minimum:15,maximum:50,description:'Candidate B in kyr; default 41.'},
 probe_m:{type:'number',minimum:0,maximum:26.38,description:'Optional extra level in metres below the top.'},
 show_result:{type:'boolean',description:'Show the comparison in MATLAB. Default true.'},
 choose_period:{type:'boolean',description:'Ask the user which short-period pair to compare, only if requested.'}
}}
// Pass one unambiguous, computed summary to the model. Keep the complete
// numerical record and spectra on disk. Never label peak strength by period.
export function coreView(v){
 if(v.stage!=='comparison')return v
 const period=v.period_kyr
 const report=[
   v.source+'。岩芯长 '+v.thickness_m+' m，通道 '+v.channel+'，顶为 0，向下变老。假设恒速且无间断。',
   'A 与 B 共用同一个 '+v.short_mtm_m.toFixed(4)+' m 短波峰（Acycle MTM）。把它解释为 '+period[0]+' 或 '+period[1]+' kyr 不改变谱功率，不能按峰强判断谁对。C 将长波带内的 '+v.long_hann_m.toFixed(4)+' m 峰（Hann）暂定为 405 kyr。',
   '| 假设 | 周期 (kyr) | 速率 (cm/kyr) | 时长 (Myr) |\n|:--|--:|--:|--:|\n'+period.map((p,i)=>'| '+'ABC'[i]+' | '+p+' | '+v.rate_cm_kyr[i].toFixed(4)+' | '+(v.duration_kyr[i]/1000).toFixed(3)+' |').join('\n'),
   '浮动年龄 = 深度 × 假设周期 / 实测波长。',v.age_markdown,
   '长波只有约 '+(v.thickness_m/v.long_hann_m).toFixed(1)+' 个周期。若改用 MTM 估计长波，峰位为 '+v.long_mtm_m.toFixed(4)+' m，C 的时长变为 '+(v.sensitivity_long_mtm_kyr/1000).toFixed(3)+' Myr。长、短波来自同一记录，不能独立验证轨道归属。这是预选频带的条件估计。'
 ].join('\n\n')
 const {status,stage,action,run_id,method,channel,presentation,artifacts}=v
 return {status,stage,action,run_id,method,channel,presentation,artifacts,report_markdown:report}
}
export async function apply(ctx,config){
 ctx.systemPrompt.section({name:'wtcdemo6:protocol',order:3200,text:prompt,interpolate:false})
 ctx.tools.register({name:'acycle_cip1',description:coreDescription,parameters:coreSchema,
  output:{schema:{type:'object',additionalProperties:true},render:(args,value)=>renderResult(args,coreView(value))},
  async execute(args,exec){
   if(Object.keys(args).some(k=>!Object.hasOwn(coreSchema.properties,k)))throw Error('Unknown CIP option')
   const {choose_period,...opts}=args
   if(choose_period){
    const a='23 与 41 kyr',b='19 与 23 kyr'
    const q={id:'cip_period',header:'CIP 1 · 同一短波峰',question:'希望对比哪两种周期假设？另用长波作 405 kyr 条件检验。',
      options:[{label:a,description:'岁差与斜率两种解释。'},{label:b,description:'只改变岁差周期，检查敏感性。'}]}
    const result=await askChoice(ctx,exec,q,a,b)
    if(!['auto','manual'].includes(result))return {stage:'paused',instruction:'尚未选择周期，未执行。'}
    ;[opts.first_kyr,opts.second_kyr]=result==='auto'?[23,41]:[19,23]
   }
   const value=await bridge(config,{...opts,action:'cip1'},exec.signal)
   return attachOutputs(ctx,value,config.workspace,exec,deliveryConfig(config))
  }
 })
 ctx.tools.register({name:'acycle_wtc_demo',description,parameters:schema,
  output:{schema:{type:'object',additionalProperties:true},render:renderResult},
  async execute(args,exec){
   if(Object.keys(args).some(k=>!Object.hasOwn(schema.properties,k)))throw Error('Unknown option')
   const scoped={...args,_owner:createHash('sha256').update(String(exec.agent?.session?.id??exec.agent?.id??'local')).digest('hex')}
   const first=await bridge(config,scoped,exec.signal,args.action==='wait'?progressFor(exec):undefined)
   let value=first
   if(first.stage==='needs_choice'){
    const choice=await ask(ctx,exec,first)
    if(choice==='paused'||choice==='unavailable')return {...first,stage:choice,instruction:'未确认，已暂停。没有运行预处理或相干。如要求用人工文件，完成后发送两个文件名。'}
    exec.signal.throwIfAborted()
    value=await bridge(config,{...scoped,_choice:choice},exec.signal)
    if(first.noaa)(value.preparation||value).noaa=first.noaa
   }
   if(value.stage==='awaiting_review'&&['run','resume'].includes(args.action??'run')){
    value=await superviseReview(ctx,exec,config,value,scoped._owner)
    exec.signal.throwIfAborted()
   }
   if(args.action==='points')value.point_guidance='For selected points reproduce comparison_markdown verbatim, then interpret concisely. Do not retype or recalculate its numbers elsewhere. Use time_order verbatim. SB-14 / SB-12 is a stalagmite join at 425 ka; 384 ka is another boundary. 左新右老，地质时间从右向左。 Report the strongest change using R2_change_youngest_minus_oldest, not letter order. A map crossover is not a dated event. Begin with the observation; keep explanations brief. Always copy presentation.display_markdown exactly, including its angle brackets. If absent never make up a file path or say that a file is attached. The SB codes denote stalagmites (石笋), not ocean cores. When asked for a mechanism, include one physical hypothesis, one confounder and one discriminating test, without asserting causality. Compare 23 and 41 kyr at matched ages; do not assume a transition, causality, significance or lead/lag. Distinguish pointwise threshold from field significance. Cave and marine proxies are not direct measurements of orbital forcing. For LR04 note orbital tuning. '
   if(!value.artifacts)return value
   const result=await attachOutputs(ctx,value,config.workspace,exec,deliveryConfig(config))
   if(!result.presentation?.display_markdown)result.local_files=value.artifacts
   return result
  }
 })
}
