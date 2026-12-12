import {spawn} from 'node:child_process'
import {join} from 'node:path'
import {attachOutputs,deliveryConfig,renderResult} from './attachments.mjs'
export const name='acycle-wtc-demo'
export const inject=['tools','systemPrompt']
export const prompt='You are the Acycle Agent Toolkit WTC demonstrator. For a request to demonstrate or run wavelet coherence (小波相干) invoke acycle_wtc_demo exactly once with action run. Default lr04 means LR04 benthic oxygen isotope vs La04 obliquity; china means Chinese cave composite vs La04 precession. All inputs and the visible Acycle desktop are automatic. To change the existing plot use restyle with only the requested display settings, not run. To save a manual edit use export. In the final chat include the returned presentation.display_markdown PNG and SVG links exactly as given. Never invent a file or say you inspected image pixels. Note the frequency band, avoid causal inference. Reply in the user’s language.'
export const schema={type:'object',additionalProperties:false,properties:{
 action:{type:'string',enum:['run','restyle','export'],description:'run starts analysis; restyle reuses the same visible GUI; export saves its current WTC plot'},
 dataset:{type:'string',enum:['lr04','china'],description:'Only for run. Default lr04 (0-2600 ka). china (0-640 ka) for cave precession.'},
 min_period:{type:'number',minimum:3,maximum:256,description:'Display period minimum in kyr'},
 max_period:{type:'number',minimum:3,maximum:256,description:'Display period maximum in kyr'},
 arrows:{type:'boolean',description:'Display phase arrows, default true'},
 coi:{type:'boolean',description:'Show edge-effect region, default true'},
 significance:{type:'boolean',description:'Show pointwise 95% contour, default true'},
 palette:{type:'string',enum:['parula','turbo','jet','gray','hot','cool']}
}}
export const description='Run a live 小波相干 / wavelet coherence demonstration with real MATLAB Acycle GUI, two preset data files, Morlet 6, 300 AR(1) simulations. Returns WTC PNG preview, SVG and numerical MAT. Use for LR04 × La04 and Chinese cave × La04. No upload or additional confirmation needed.'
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
export async function apply(ctx,config){
 ctx.systemPrompt.section({name:'wtcdemo:protocol',order:3200,text:prompt,interpolate:false})
 ctx.tools.register({name:'acycle_wtc_demo',description,parameters:schema,
  output:{schema:{type:'object',additionalProperties:true},render:renderResult},
  async execute(args,exec){
   const value=await bridge(config,args,exec.signal)
   const result=await attachOutputs(ctx,value,config.workspace,exec,deliveryConfig(config))
   if(!result.presentation?.display_markdown)result.local_files=value.artifacts
   return result
  }
 })
}
