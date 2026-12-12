// One user turn. The official SDK owns the session, prompt, compaction, routing and tool loop.
import {DeepSeekHarness} from '@deepseek-ai/dsh-sdk-client'
import {createRequire} from 'node:module'
import {join,resolve,dirname} from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {readFile,writeFile,mkdir} from 'node:fs/promises'
import {createHash} from 'node:crypto'
const here=dirname(fileURLToPath(import.meta.url)), require=createRequire(import.meta.url)
const url=p=>pathToFileURL(p).href, pkg=n=>url(require.resolve('@deepseek-ai/dsh-'+n))
const read=async p=>JSON.parse(await readFile(p,'utf8'))
const hash=b=>createHash('sha256').update(b).digest('hex')
const root=resolve(process.argv[2]), id=process.argv[3], work=join(root,'workspace')
const addon=join(root,'Acycle_Harness_Light_0.7.2-3'), menuRoot=join(addon,'runtime/menu')
const python=join(root,'acycle-python'), plugin=join(root,'plugin/package/index.mjs')
const prompt=await read(join(here,'prompts.json')), b=await read(join(root,'inputs/brief.json'))
const key=process.env.DEEPSEEK_API_KEY
if(!key || !/^[ABCDE]$/.test(id)) throw Error('missing configuration')
// Trigger pressure at 1/8 of the native window. Scale the default tail (0.16)
// by the threshold change (0.125 / 0.8) to keep the same tail/trigger fraction.
const compactPolicy={auto:true,thresholdRatio:0.125,retainRatio:0.025}
const patch=[
 {id:'compaction-basic',config:compactPolicy},
 {id:'llm-deepseek',config:{reasoningEffort:'max',maxTokens:131072,models:[
  {id:'deepseek-flash',name:'DeepSeek-V4.1-Flash',contextWindow:1048576,inputModalities:['text','image'],systemPromptUpdate:'in-history',toolUpdate:'addition-only'}
 ]}},
 ...['persistent-bash','persistent-pwsh','terminal-bash','terminal-pwsh','pty'].map(id=>({id,disabled:true})),
 {id:'agent-loop',config:{agents:[],maxParallelToolCalls:1}},
 {insert:[
  {id:'session-query',name:pkg('session-query-sqlite'),config:{path:':memory:',openAt:'never'}},
  {id:'web',name:pkg('web'),config:{searchProvider:'deepseek-search-api',fetchProvider:'deepseek-fetch-api'}},
  {id:'web-deepseek-api',name:pkg('web-deepseek-api'),config:{count:5,searchBilling:'api-key',fetchBilling:'api-key',
   searchBaseURL:'https://api.deepseek.com/v1/tools',searchApiKeyEnv:'DEEPSEEK_API_KEY',
   fetchBaseURL:'https://api.deepseek.com/v1/tools',fetchApiKeyEnv:'DEEPSEEK_API_KEY'}},
  {id:'tool-web',name:pkg('tool-web'),config:{search:true,fetch:true,searchTimeoutMs:60000,fetchTimeoutMs:60000}},
  {id:'acycle-skills',name:pkg('skill')},{id:'acycle-tool-skill',name:pkg('tool-skill')},
  {id:'acycle-present',name:pkg('tool-present')},
  {id:'acycle-matlab',name:url(plugin),config:{python,workspace:work,menuRoot,
   acycleRoot:join(menuRoot,'upstream/master'),matlabExecutable:process.env.MATLAB_EXECUTABLE,backend:'local'}}
 ]}
]
const patchFile=join(root,'host.patch.yml')
await writeFile(patchFile,JSON.stringify(patch,null,2))
const files=b.channels.map(c=>c+'.csv')
for(const file of [...files,...b.images])if(hash(await readFile(join(work,file)))!==b.hashes[file])throw Error('measurement mismatch')
const user=prompt.common+'\n\n'+prompt[id]+'\n\nAcycle workspace: '+work+
 '. Files (two numeric columns, no header): '+files.join(', ')+'. Column 1: '+
 (id==='C'?'height':'depth')+' ('+b.unit+'). Column 2: '+(id==='A'?'the color channel named in each file (luma = luminance)':'proxy value')+'.'
const blocks=[{type:'text',text:user}]
for(const f of b.images)blocks.push({type:'image',data:(await readFile(join(work,f))).toString('base64'),mimeType:'image/png'})
const env={...process.env,CIP_WIRE:join(root,'wire.jsonl'),CIP_PROMPTS:join(here,'prompts.json'),CIP_CASE:id,
 NODE_OPTIONS:[process.env.NODE_OPTIONS,'--import='+url(join(here,'wire.mjs'))].filter(Boolean).join(' ')}
delete env.DSH_SYSTEM_PROMPT
const harness=new DeepSeekHarness({dshHome:join(root,'dsh'),profile:'sdk-minimal',patches:[patchFile],cwd:work,processCwd:work,
 provider:'deepseek-official',model:'deepseek-flash',reasoningEffort:'max',maxTokens:131072,
 initializeTimeoutMs:120000,requestTimeoutMs:21600000,env})
const log={case:id,sdk:(await read(require.resolve('@deepseek-ai/dsh-sdk-client/package.json'))).version,
 plugin_sha256:hash(await readFile(plugin)),inputs:b.hashes,compactPolicy,compactEvents:[],user,common_sha256:hash(prompt.common),
 case_sha256:hash(prompt[id]),status:'starting',tools:[],usage:[],events:{},start:new Date().toISOString()}
try{
 await harness.start()
 const session=harness.session()
 log.session=session.id
 const result=await session.run(blocks,{onNotification(n){
  if(n.method!=='session.event')return
  const {type,data}=n.params.event
  log.events[type]=(log.events[type]??0)+1
  if(['compaction/start','compaction/summary','compaction/end'].includes(type)){
   log.compactEvents.push({type,afterStep:log.events['assistant/message']||0,afterTool:log.tools.length,failed:!!data?.error})
   console.log('compaction',type,log.events['assistant/message']||0,!!data?.error)
  }
  if(type==='turn/end' && data.reason?.kind==='error'){
   log.failure={code:data.reason.error?.code,message:String(data.reason.error?.message||'').slice(0,400)}
  }
  if(type==='tool/call'){
   log.tools.push({id:data.callId,name:data.name,args:data.arguments??data.args??data.input})
   console.log('tool',log.tools.length,/^[a-z0-9_]+$/i.test(data.name)?data.name:'other')
  }
  if(type==='tool/result'){
   const m=data.message,call=log.tools.find(c=>c.id===m?.toolCallId)
   if(call){
    call.error=!!m.isError
    const raw=(m.content||[]).filter(x=>x.type==='text').map(x=>x.text).join('\n')
    call.result_sha256=hash(raw)
    if(call.name.startsWith('acycle_'))call.result=raw
   }
  }
  if(data?.usage)log.usage.push({step:data.step,type,usage:data.usage})
 }})
 log.finish=result.finishReason
 log.answer=result.finalResponse
 log.status=result.finalResponse?.trim()?'answered':'empty'
}catch(e){
 log.status='failed'
 log.failure=String(e?.message||e).replaceAll(key,'[redacted]').slice(0,1000)
}finally{
 await harness.close().catch(()=>{})
 log.end=new Date().toISOString()
 await writeFile(join(root,'turn.json'),JSON.stringify(log,null,2))
 console.log('session',log.status,'tools',log.tools.length)
}
if(log.status!=='answered')process.exitCode=1
// Only explicit artifacts. No session logs, model streams, credentials, web page bodies or environment dumps.
const publicDir=join(root,'public')
const wires=(await readFile(join(root,'wire.jsonl'),'utf8').catch(()=>'')).split('\n').filter(Boolean).map(s=>JSON.parse(s))
log.wire=wires
const data=JSON.stringify(log,null,2)
for(const needle of [key,Buffer.from(key).toString('base64'),encodeURIComponent(key)])if(data.includes(needle))throw Error('Credential in export')
if(/sk-[a-z0-9_-]{16,}|github_pat_|gh[pousr]_[a-z0-9]{15,}|bearer\s+[a-z0-9_=-]{16,}/i.test(data))throw Error('Unexpected secret-like text in export')
await mkdir(publicDir)
await writeFile(join(publicDir,id+'.json'),data)
const calls=wires.filter(e=>e.kind==='model'&&!e.summary)
console.log('Route checks:',calls.length,'requests,',wires.filter(e=>e.kind==='http'&&e.status===200).length,'HTTP 200')
if(!calls.length||!calls[0].workflow||!calls[0].assignment_in_user||!calls[0].no_assignment_in_system||calls.some(r=>r.effort!=='max'||r.max_tokens!==131072)||log.finish!=='completed')process.exitCode=1

