import {createHash} from 'node:crypto'
import {spawn} from 'node:child_process'
import {join} from 'node:path'
import {attachOutputs,deliveryConfig,renderResult} from './attachments.mjs'
export const name='acycle-wtc-demo4'
export const inject=['tools','systemPrompt']
export const prompt='You are Acycle WTC Demo 4. Use acycle_wtc_demo. Default China cave vs LR04 is china_lr04. Use catalog to find, download to import NOAA, prepare for preprocessing only. This tool asks about preprocessing itself. If stage manual, paused or unavailable, explain and STOP. If user finished manual DATA preparation call resume with manual_files if supplied. For WTC call run (or resume for manual DATA). If asked to preview or show parameters BEFORE analysis, set review=true. The tool itself also asks about running when review=true. The user may select the MATLAB button and get the result in the same call, or return to chat. If stage review_closed stop. At awaiting_review report input filenames, defaults, agent_changes and proposed settings, explain why, offer Run by myself in the open window or 我改好了 in chat (no Tab needed), STOP and wait. Do not issue any further calls in this turn. If the user already clicked Run by myself or asks to collect a manual result, use collect, NEVER run or resume; this does not recompute. If they ask to wait for the manual button, call wait. If they clicked points, use points directly. For results report executed_by and review.human_changes. While reviewing, use inspect for readback only. When user says 我改好了 or asks to execute the edited parameters, use execute, NOT run/resume. This reads live controls and closes only the form after success. Report review.human_changes, final parameters and returned image links. Use restyle/export on the live result. For any question about clicked points or letters call points (include_plot=true for marked SVG). If no points, ask for clicks on the MATLAB WTC heatmap. Do not invent readouts. Read the numeric matrix, COI, ratio95, phase and neighborhood. For selected points reproduce comparison_markdown verbatim, then interpret concisely. Do not retype or recalculate its numbers elsewhere. Use time_order verbatim. SB-14 / SB-12 is a stalagmite join at 425 ka; 384 ka is another boundary. 左新右老，地质时间从右向左。 Report the strongest change using R2_change_youngest_minus_oldest, not letter order. A map crossover is not a dated event. Begin with the observation; keep explanations brief. Always copy presentation.display_markdown exactly, including its angle brackets. If absent never make up a file path or say that a file is attached. The SB codes denote stalagmites (石笋), not ocean cores. When asked for a mechanism, include one physical hypothesis, one confounder and one discriminating test, without asserting causality. Compare 23 and 41 kyr at matched ages; do not assume a transition, causality, significance or lead/lag. Distinguish pointwise threshold from field significance. Cave and marine proxies are not direct measurements of orbital forcing. For LR04 note orbital tuning. Reply in user language. Preserve presentation.display_markdown.'
export const description='Live Acycle WTC with optional parameter handoff. run review=true stages only. inspect reads edits. execute uses those edits. collect retrieves a completed manual run. wait listens for the manual button. points reads selections and nearby cells from the current MATLAB plot.'
export const schema={type:'object',additionalProperties:false,properties:{
 action:{type:'string',enum:['catalog','download','refresh','prepare','run','resume','inspect','execute','wait','collect','points','clear_points','restyle','export'],description:'Use run + review=true for a parameter preview. execute after GUI edits. collect after the user clicked Run by myself. wait only if requested. points to interpret user selections.'},
 review:{type:'boolean',description:'Open editable parameter form, then STOP before calculating. Only on run/resume.'},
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
function bridge(cfg,args,signal){
 return new Promise((ok,bad)=>{
  const env=Object.fromEntries(Object.entries(process.env).filter(([k])=>/^(LANG|LANGUAGE|LC_ALL|LC_CTYPE|PATH|HOME|USER|LOGNAME|SHELL|TMPDIR|TMP|TEMP|DISPLAY|XAUTHORITY|MLM_LICENSE_FILE|LM_LICENSE_FILE|MATLAB_PREFDIR|MW_BATCH_LICENSING_ONLINE|__CF_USER_TEXT_ENCODING|XDG_RUNTIME_DIR|XDG_CONFIG_HOME|DBUS_SESSION_BUS_ADDRESS)$/.test(k)))
  const p=spawn(cfg.python,['-I',join(cfg.demoRoot,'demo.py')],{cwd:cfg.demoRoot,env,signal,stdio:['pipe','pipe','ignore']})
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
async function askRun(ctx,exec,v){
 const chat='我改好后发消息',button='我自己点 Run，自动收图'
 const p=v.proposed, d=v.defaults
 const q={id:'review_wtc',header:'小波相干 · 谁来执行？',
  question:`参数窗已打开，尚未计算。周期范围 ${d.min_period}–${d.max_period} → ${p.min_period}–${p.max_period} kyr，MC ${p.monte_carlo} 对，箭头门槛 ${d.phase_threshold} → ${p.phase_threshold}。你想自己运行吗？`,
  options:[{label:chat,description:'先查看说明，改完告诉 DeepSeek「我改好了」。'},
   {label:button,description:'在 MATLAB 点击 Run by myself。此回合等待最多 10 分钟，完成后自动收图。'}]}
 return askChoice(ctx,exec,q,chat,button)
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

export async function apply(ctx,config){
 ctx.systemPrompt.section({name:'wtcdemo4:protocol',order:3200,text:prompt,interpolate:false})
 ctx.tools.register({name:'acycle_wtc_demo',description,parameters:schema,
  output:{schema:{type:'object',additionalProperties:true},render:renderResult},
  async execute(args,exec){
   if(Object.keys(args).some(k=>!Object.hasOwn(schema.properties,k)))throw Error('Unknown option')
   const scoped={...args,_owner:createHash('sha256').update(String(exec.agent?.session?.id??exec.agent?.id??'local')).digest('hex')}
   const first=await bridge(config,scoped,exec.signal)
   let value=first
   if(first.stage==='needs_choice'){
    const choice=await ask(ctx,exec,first)
    if(choice==='paused'||choice==='unavailable')return {...first,stage:choice,instruction:'未确认，已暂停。没有运行预处理或相干。如要求用人工文件，完成后发送两个文件名。'}
    exec.signal.throwIfAborted()
    value=await bridge(config,{...scoped,_choice:choice},exec.signal)
    if(first.noaa)(value.preparation||value).noaa=first.noaa
   }
   if(value.stage==='awaiting_review'&&['run','resume'].includes(args.action??'run')){
    const choice=await askRun(ctx,exec,value)
    exec.signal.throwIfAborted()
    if(choice==='manual'){
     value=await bridge(config,{action:'wait',_owner:scoped._owner,_review_id:value.review_id},exec.signal)
    }else{
     value.execution_choice=choice==='auto'?'chat':choice
     value.instruction='先说明参数并等我。可改完后发消息执行，或点击 Run by myself，之后告诉你取回结果。'
    }
   }
   if(!value.artifacts)return value
   const result=await attachOutputs(ctx,value,config.workspace,exec,deliveryConfig(config))
   if(!result.presentation?.display_markdown)result.local_files=value.artifacts
   return result
  }
 })
}
