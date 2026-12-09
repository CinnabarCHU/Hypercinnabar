// One fresh model session, one frozen public task, no examiner or answer key.
import { DeepSeekHarness } from '@deepseek-ai/dsh-sdk-client'
import { Context } from '@deepseek-ai/cordis'
import AttachmentStore from '@deepseek-ai/dsh-attachment-local'
import { constants, writeSync, writeFileSync, renameSync } from 'node:fs'
import { readFile, writeFile, mkdir, chmod, copyFile, cp, realpath, symlink } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { createRequire } from 'node:module'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath,pathToFileURL } from 'node:url'
import { parseArgs } from 'node:util'

import { model, effort, limits, countCalls } from './budget.mjs'

const here=dirname(fileURLToPath(import.meta.url)),require=createRequire(import.meta.url)
const {values}=parseArgs({options:{addon:{type:'string'},plugin:{type:'string'},output:{type:'string'}}})
const key=process.env.OPENAI_API_KEY
if(!key||process.env.DEEPSEEK_API_KEY)throw Error('This offline task requires only the OpenAI test key')
const hash=b=>createHash('sha256').update(b).digest('hex')
const safe=s=>String(s).replaceAll(key,'[REDACTED]').replaceAll(Buffer.from(key).toString('base64'),'[REDACTED]').replace(/sk-[A-Za-z0-9_.*-]+/g,'[REDACTED]')
const requested=resolve(values.output);await mkdir(requested,{recursive:false})
const output=await realpath(requested),addon=await realpath(values.addon),plugin=await realpath(values.plugin)
const workspace=join(output,'workspace'),dshHome=join(output,'harness-home')
await mkdir(workspace);const bridgeRoot=join(output,'addon-sandbox');await mkdir(join(bridgeRoot,'state'),{recursive:true})
const matlab=process.env.MATLAB_EXECUTABLE,python=join(addon,'.venv/bin/python')
if(!matlab)throw Error('Missing guarded MATLAB executable')
await copyFile(join(addon,'addon_bridge.py'),join(bridgeRoot,'addon_bridge.py'))
await cp(join(addon,'runtime'),join(bridgeRoot,'runtime'),{recursive:true,dereference:true,mode:constants.COPYFILE_FICLONE})
const probe=join(bridgeRoot,'runtime/menu/upstream/master/code/seriesanalysis/interpolate.m')
if(await realpath(probe)!==probe)throw Error('Physical source path required')
await symlink(join(addon,'payload.zip'),join(bridgeRoot,'payload.zip'),'file')
await writeFile(join(bridgeRoot,'state/settings.json'),JSON.stringify({root:bridgeRoot,workspace,matlab,python}))
const quote=s=>"'"+s.replaceAll("'","'\\''")+"'"
const wrapper=join(output,'acycle-python');await writeFile(wrapper,'#!/bin/sh\nexec '+quote(python)+' -I '+quote(join(bridgeRoot,'addon_bridge.py'))+' "$@"\n');await chmod(wrapper,0o700)
const url=name=>pathToFileURL(require.resolve(name)).href
const patch=[
  ...['persistent-bash','persistent-pwsh','terminal-bash','terminal-pwsh','pty','llm-deepseek'].map(id=>({id,disabled:true})),
  {id:'agent-loop',config:{agents:[],maxParallelToolCalls:1}},
  {id:'system-prompt',config:{personaPrefix:'You are an Acycle scientific assistant. Answer in Chinese. Use installed MATLAB/Acycle tools for scientific calculations, preserve data, and accurately report failed or unavailable operations. Network search and terminal tools are unavailable. Do not invent results or run IDs. The tool budget is limited. If tools are no longer available, submit your best final answer in the requested format using the results already in this session.'}},
  {insert:[
    {id:'session-query',name:url('@deepseek-ai/dsh-session-query-sqlite'),config:{path:':memory:',openAt:'never'}},
    {id:'llm-pi-ai',name:url('@deepseek-ai/dsh-llm-pi-ai'),config:{providers:{'openai-acycle':{
      api:'openai-responses',baseURL:'https://api.openai.com/v1',apiKeyEnv:'OPENAI_API_KEY',compat:{supportsStrictMode:true},
      transport:'sse',timeoutMs:420000,streamIdleTimeoutMs:300000,retryPolicy:{mode:'normal',maxRetries:1},
      models:[{id:model,name:'GPT-6.2 Astra',contextWindow:1050000,maxTokens:128000,input:['text','image'],reasoningEfforts:{[effort]:effort}}]
    }}}},
    {id:'acycle-skills',name:url('@deepseek-ai/dsh-skill')},{id:'acycle-tool-skill',name:url('@deepseek-ai/dsh-tool-skill')},
    {id:'acycle-present',name:url('@deepseek-ai/dsh-tool-present')},
    {id:'acycle-matlab',name:pathToFileURL(plugin).href,config:{python:wrapper,workspace,menuRoot:join(addon,'runtime/menu'),acycleRoot:join(addon,'runtime/menu/upstream/master'),matlabExecutable:matlab,backend:'local'}}
  ]}
]
const patchFile=join(output,'blind.patch.yml');await writeFile(patchFile,JSON.stringify(patch))
const input=join(here,'input');const hashes={'TASK.md':'ecd38db2dbf15df4abce9055a1382852a331c98a666954d6bf47f9901155dc76','Section_A.csv':'c24c6bc63a5c317b3f9b6245b27d9f869d0f29592c19d401b9e0678da922aaf9','Section_B.csv':'3f8f47bc324698a7d6c290f6b878d620a6008452fc49c464aa2d90920b0d77bc'}
const files={};for(const [name,expected] of Object.entries(hashes)){files[name]=await readFile(join(input,name));if(hash(files[name])!==expected)throw Error('Frozen public fixture differs: '+name)}
const marker='## 给模型的任务\n';const doc=files['TASK.md'].toString('utf8');if(doc.split(marker).length!==2)throw Error('Task boundary missing')
const prompt=doc.split(marker)[1].trim()
const ctx=new Context(),attachments=new AttachmentStore(ctx,{dshHome}),parts=[{type:'text',text:prompt}]
for(const name of ['Section_A.csv','Section_B.csv'])parts.push({type:'file',attachment:await attachments.saveFile({name,data:files[name]})})
await ctx.fiber.dispose()
const wireFile=join(output,'wire.jsonl')
const countersFile=join(output,'budget-counts.json')
const persistCounts=trace=>{
  writeFileSync(countersFile+'.tmp',JSON.stringify(countCalls(trace.map(c=>({id:c.id,name:c.tool})))))
  renameSync(countersFile+'.tmp',countersFile)
}
persistCounts([])
const env={...process.env,ACYCLE_BLIND_COUNTS:countersFile,HARNESS_TEST_WIRE_LOG:wireFile,NODE_OPTIONS:[process.env.NODE_OPTIONS,'--import='+pathToFileURL(join(here,'wire.mjs')).href].filter(Boolean).join(' ')}
const harness=new DeepSeekHarness({dshHome,profile:'sdk-minimal',patches:[patchFile],cwd:workspace,processCwd:workspace,
  provider:'openai-acycle',model,reasoningEffort:effort,maxTokens:12288,initializeTimeoutMs:120000,requestTimeoutMs:1800000,env})
const receipt={status:'running',started_utc:new Date().toISOString(),fixture_sha256:hashes,prompt_sha256:hash(prompt),sdk:JSON.parse(await readFile(require.resolve('@deepseek-ai/dsh-sdk-client/package.json'),'utf8')).version,plugin_sha256:hash(await readFile(plugin)),model,reasoning_effort:effort,tool_budget:limits,tool_trace:[],final_turns:0}
const checkpoint=()=>writeFileSync(join(output,'receipt.json'),safe(JSON.stringify(receipt,null,2))+'\n')
function progress(tag,num,name=''){try{writeSync(3,JSON.stringify({event:tag,count:num,tool:/^[a-z_0-9]{1,60}$/.test(name)?name:undefined,elapsed_s:Math.round((Date.now()-Date.parse(receipt.started_utc))/1000)})+'\n')}catch{/* offline diagnostics */}}
function json(v){if(typeof v==='object')return v;try{return JSON.parse(v)}catch{return null}}
checkpoint()
try{
  await harness.start()
  const session=harness.session();receipt.session_id=session.id;progress('session_started',0)
  const reply=await session.run(parts,{onNotification(evt){
    if(evt.method!=='session.event')return
    const e=evt.params.event
    if(e.type==='tool/call'){
      const d=e.data,args=json(d.arguments)
      const call={id:d.callId,tool:d.name,arguments:args??null,started_utc:new Date().toISOString()}
      receipt.tool_trace.push(call);progress('tool_call',receipt.tool_trace.length,d.name)
      persistCounts(receipt.tool_trace)
      checkpoint()
    }else if(e.type==='tool/result'){
      const msg=e.data.message,call=receipt.tool_trace.find(c=>c.id===msg?.toolCallId)
      if(!call)return
      call.ended_utc=new Date().toISOString();call.error=Boolean(msg.isError)
      for(const b of msg.content??[]){
        if(b.type!=='text')continue
        const val=json(b.text)
        if(val&&typeof val==='object'){
          if(typeof val.run_id==='string'){call.run_id=val.run_id;call.run_status=val.status;call.operation=val.operation}
          if(typeof val.input_sha256==='string')call.input_sha256=val.input_sha256
        }
        if(call.error&&!call.diagnostic)call.diagnostic=safe(b.text).slice(0,1100)
      }
      progress(call.error?'tool_error':'tool_return',receipt.tool_trace.length,call.tool);checkpoint()
    }
  }})
  if(typeof reply.finalResponse!=='string'||!reply.finalResponse.trim())throw Error('No final model text')
  const answer=Buffer.from(reply.finalResponse,'utf8');await writeFile(join(output,'answer.md'),answer,{flag:'wx'})
  receipt.answer_sha256=hash(answer);receipt.status='answered';receipt.final_turns=1;receipt.finish_reason=reply.finishReason;progress('answer_frozen',receipt.tool_trace.length)
}catch(e){receipt.status='failed';receipt.diagnostic=safe(e?.message??e).slice(0,900);process.exitCode=1}
finally{try{await harness.close()}catch(e){receipt.close_error=safe(e?.message??e).slice(0,300)}receipt.finished_utc=new Date().toISOString();checkpoint()}
