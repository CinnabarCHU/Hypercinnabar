import {spawn} from 'node:child_process'
import {join} from 'node:path'
import {attachOutputs,deliveryConfig,renderResult} from './attachments.mjs'
export const name='acycle-wtc-demo2'
export const inject=['tools','systemPrompt']
export const prompt='You are Acycle WTC Demo 2. Always call acycle_wtc_demo for data or analysis. Default pair china_lr04 is Cheng et al. cave δ18O vs LR04. Use catalog for local inventory. For the NOAA link or a request to obtain the two records call download, then report the real source and files. If asked to show Acycle or refresh set show_workspace=true. Use prepare only if the user asks for preprocessing alone. For wavelet coherence call run directly. This tool asks the user itself if preprocessing is needed. Never pre-answer or ask twice. If stage is manual, paused or unavailable, report the situation and required filenames and END THIS TURN. When the user explicitly says they finished processing, call resume, supplying manual_files only if they specify custom filenames. For changes to a live result use restyle or export. Report retrieval truthfully: local_verified is a cache hit. Include presentation.display_markdown for successful plots, avoid causal claims, respond in the user’s language.'
export const description='Acycle desktop and NOAA data workflow. Download the verified China record, inspect the workspace, prepare or run WTC. Preprocessing triggers a native question automatically. Never call resume unless the user finished manual work.'
export const schema={type:'object',additionalProperties:false,properties:{
 action:{type:'string',enum:['catalog','download','refresh','prepare','run','resume','restyle','export'],description:'download imports, prepare asks if needed and stops before WTC, run asks then computes, resume reads manually prepared series'},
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
 ctx.systemPrompt.section({name:'wtcdemo2:protocol',order:3200,text:prompt,interpolate:false})
 ctx.tools.register({name:'acycle_wtc_demo',description,parameters:schema,
  output:{schema:{type:'object',additionalProperties:true},render:renderResult},
  async execute(args,exec){
   if(Object.keys(args).some(k=>!Object.hasOwn(schema.properties,k)))throw Error('Unknown option')
   const first=await bridge(config,args,exec.signal)
   let value=first
   if(first.stage==='needs_choice'){
    const choice=await ask(ctx,exec,first)
    if(choice==='paused'||choice==='unavailable')return {...first,stage:choice,instruction:'未确认，已暂停。没有运行预处理或相干。如要求用人工文件，完成后发送两个文件名。'}
    exec.signal.throwIfAborted()
    value=await bridge(config,{...args,_choice:choice},exec.signal)
    if(first.noaa)(value.preparation||value).noaa=first.noaa
   }
   if(!value.artifacts)return value
   const result=await attachOutputs(ctx,value,config.workspace,exec,deliveryConfig(config))
   if(!result.presentation?.display_markdown)result.local_files=value.artifacts
   return result
  }
 })
}
