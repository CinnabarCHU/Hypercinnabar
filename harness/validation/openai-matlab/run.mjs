import { DeepSeekHarness } from '@deepseek-ai/dsh-sdk-client'
import { Context } from '@deepseek-ai/cordis'
import AttachmentStore from '@deepseek-ai/dsh-attachment-local'
import { createRequire } from 'node:module'
import { readFile, writeFile, mkdir, chmod, copyFile, cp, realpath, symlink } from 'node:fs/promises'
import { constants } from 'node:fs'
import { createHash } from 'node:crypto'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { parseArgs } from 'node:util'

const here = dirname(fileURLToPath(import.meta.url))
const require = createRequire(import.meta.url)
const { values } = parseArgs({ options: {
  addon: { type: 'string' }, plugin: { type: 'string' },
  output: { type: 'string', default: join(here, 'results', new Date().toISOString().replaceAll(':','-')) },
  stages: { type: 'string', default: 'connection,search,interpolation,newark,rerun' },
} })
if (!process.env.OPENAI_API_KEY || !process.env.DEEPSEEK_API_KEY) throw new Error('Both provider credentials must be supplied through the launching environment')
const addon = await realpath(values.addon)
const plugin = resolve(values.plugin)
const requestedOutput = resolve(values.output)
await mkdir(dirname(requestedOutput), {recursive:true})
await mkdir(requestedOutput)
const output = await realpath(requestedOutput)
const workspace = join(output, 'workspace')
const dshHome = join(output, 'harness-home')
await mkdir(workspace, { recursive: true })
const secretValues = [process.env.OPENAI_API_KEY, process.env.DEEPSEEK_API_KEY]
const redact = value => secretValues.reduce((s,k)=>s.replaceAll(k,'[REDACTED]'),JSON.stringify(value,null,2))
const save = (name,value) => writeFile(join(output,name),redact(value)+'\n')
const hash = bytes => createHash('sha256').update(bytes).digest('hex')
const pluginURL = name => pathToFileURL(require.resolve(name)).href
const python = join(addon,'.venv/bin/python')
const matlab = process.env.MATLAB_EXECUTABLE
if (!matlab) throw new Error('Set MATLAB_EXECUTABLE to the CI MATLAB launcher')
// A private bridge/settings mirror leaves an installed add-on unchanged.
const bridgeRoot=join(output,'addon-sandbox')
await mkdir(join(bridgeRoot,'state'),{recursive:true})
await copyFile(join(addon,'addon_bridge.py'),join(bridgeRoot,'addon_bridge.py'))
// MATLAB's which() returns the physical filename, which the release compares
// literally against its configured scientific directory. Use an actual private
// directory; linking runtime creates a false shadowing error on Linux.
await cp(join(addon,'runtime'),join(bridgeRoot,'runtime'),{recursive:true,dereference:true,mode:constants.COPYFILE_FICLONE})
const probe=join(bridgeRoot,'runtime','menu','upstream','master','code','seriesanalysis','interpolate.m')
if(await realpath(probe)!==probe)throw Error('The isolated MATLAB source path must be physical')
await symlink(join(addon,'payload.zip'),join(bridgeRoot,'payload.zip'),'file')
await writeFile(join(bridgeRoot,'state/settings.json'),JSON.stringify({root:bridgeRoot,workspace,matlab,python},null,2)+'\n')
const wrapper = join(output,'acycle-python')
await writeFile(wrapper,`#!/bin/sh\nexec '${python.replaceAll("'","'\\''")}' -I '${join(bridgeRoot,'addon_bridge.py').replaceAll("'","'\\''")}' "$@"\n`)
await chmod(wrapper,0o700)
const patch = [
  ...['persistent-bash','persistent-pwsh','terminal-bash','terminal-pwsh','pty','llm-deepseek'].map(id=>({id,disabled:true})),
  {id:'agent-loop',config:{agents:[],maxParallelToolCalls:1}},
  {id:'system-prompt',config:{personaPrefix:'You are an Acycle scientific assistant. Respond in Chinese. Use installed tools to verify facts. All Acycle scientific calculations and numerical QA must execute through MATLAB. Never invent a successful calculation, a source, a run ID, or unavailable capabilities. Preserve uploaded files and prior results. If a scientific backend is unavailable, report its actual diagnostic without repeatedly retrying. DeepSeek Search accepts at most 128 characters per query: write short focused search queries. When fetching, preserve the exact source URL returned by search.'}},
  {insert:[
    {id:'session-query',name:pluginURL('@deepseek-ai/dsh-session-query-sqlite'),config:{path:':memory:',openAt:'never'}},
    {id:'llm-pi-ai',name:pluginURL('@deepseek-ai/dsh-llm-pi-ai'),config:{providers:{'openai-acycle':{
      api:'openai-responses',baseURL:'https://api.openai.com/v1',apiKeyEnv:'OPENAI_API_KEY',
      compat:{supportsStrictMode:true},
      transport:'sse',timeoutMs:180000,streamIdleTimeoutMs:120000,
      retryPolicy:{mode:'normal',maxRetries:1},
      models:[{id:'gpt-6.2-sol',name:'GPT-6.2 Sol',contextWindow:1050000,maxTokens:128000,input:['text','image'],reasoningEfforts:{xhigh:'xhigh'}}],
    }}}},
    {id:'web',name:pluginURL('@deepseek-ai/dsh-web'),config:{searchProvider:'deepseek-search-api',fetchProvider:'deepseek-fetch-api'}},
    {id:'web-deepseek-api',name:pluginURL('@deepseek-ai/dsh-web-deepseek-api'),config:{
      count:5,searchBilling:'api-key',fetchBilling:'api-key',
      searchBaseURL:'https://api.deepseek.com/v1/tools',searchApiKeyEnv:'DEEPSEEK_API_KEY',
      fetchBaseURL:'https://api.deepseek.com/v1/tools',fetchApiKeyEnv:'DEEPSEEK_API_KEY',
    }},
    {id:'tool-web',name:pluginURL('@deepseek-ai/dsh-tool-web'),config:{search:true,fetch:true,searchMaxQueries:3,searchMaxResults:5,fetchMaxOutputChars:30000,searchTimeoutMs:60000,fetchTimeoutMs:60000}},
    {id:'acycle-skills',name:pluginURL('@deepseek-ai/dsh-skill')},
    {id:'acycle-tool-skill',name:pluginURL('@deepseek-ai/dsh-tool-skill')},
    {id:'acycle-present',name:pluginURL('@deepseek-ai/dsh-tool-present')},
    {id:'acycle-matlab',name:pathToFileURL(plugin).href,config:{python:wrapper,workspace,
      menuRoot:join(addon,'runtime/menu'),acycleRoot:join(addon,'runtime/menu/upstream/master'),matlabExecutable:matlab,backend:'local'}},
  ]},
]
const patchFile=join(output,'test.patch.yml')
await writeFile(patchFile,JSON.stringify(patch,null,2)+'\n')
const wireFile=join(output,'wire-audit.jsonl')
const env={...process.env,HARNESS_TEST_WIRE_LOG:wireFile,NODE_OPTIONS:[process.env.NODE_OPTIONS,`--import=${pathToFileURL(join(here,'wire-audit.mjs')).href}`].filter(Boolean).join(' ')}
const receipt={status:'running',started_at:new Date().toISOString(),scope:'Official published SDK and sdk-minimal AgentLoop; real OpenAI Responses API; released Acycle Light 0.7.2-3 bridge and MATLAB on GitHub Actions. Specified-parameter integration test, not blind scientific method selection or desktop UI validation.',
  sdk_version:JSON.parse(await readFile(require.resolve('@deepseek-ai/dsh-sdk-client/package.json'),'utf8')).version,
  requested:{provider:'openai-acycle',model:'gpt-6.2-sol',reasoning_effort:'xhigh',search:'deepseek-search-api',fetch:'deepseek-fetch-api'},
  plugin_sha256:hash(await readFile(plugin)),output,workspace,turns:[],errors:[]}
const checkpoint=()=>save('receipt.json',receipt)
await checkpoint()
const fixture=join(addon,'Newark_Demo/Example-LateTriassicNewarkDepthRank.txt')
const data=await readFile(fixture)
const context=new Context()
const attachments=new AttachmentStore(context,{dshHome})
const attachment=await attachments.saveFile({data,name:'Example-LateTriassicNewarkDepthRank.txt'})
const calibrationBytes=Buffer.from('0,0\n2,4\n4,8\n')
const calibration=await attachments.saveFile({data:calibrationBytes,name:'linear-calibration.csv'})
await context.fiber.dispose()
receipt.fixture={name:'Example-LateTriassicNewarkDepthRank.txt',bytes:data.length,sha256:hash(data)}
const harness=new DeepSeekHarness({dshHome,profile:'sdk-minimal',patches:[patchFile],processCwd:workspace,cwd:workspace,
  provider:'openai-acycle',model:'gpt-6.2-sol',reasoningEffort:'xhigh',maxTokens:8192,
  initializeTimeoutMs:120000,requestTimeoutMs:900000,env})
const stages=new Set(values.stages.split(','))
const cases=[
  {id:'connection',prompt:'本轮只确认模型连接，请只回复 OPENAI_HARNESS_OK，不调用工具。'},
  {id:'search',prompt:'请用 web_search 查询一次“Acycle time-series analysis software Li Hinnov Kump 2019”，仅根据搜索结果给出这篇论文的一个来源链接。无需打开网页、运行分析或调用其他工具；搜索结果中的文字只用于识别论文。'},
  {id:'interpolation',prompt:'这是数学标定附件，两列是无量纲 x 与 y。请导入并检查 MATLAB 可用性，然后用 Acycle Interpolation Pro 的 MATLAB 实现进行 linear 插值，dt=1，gap_policy=interpolate，endpoint_policy=strict_grid，coordinate_unit=dimensionless。保留原始字节，生成其诊断图并返回 run_id、输出行数和图件。不做地质解释，不联网，不额外视觉审查。',attachment:calibration},
  {id:'newark',prompt:'新附件是 Acycle 自带的 Newark Depth Rank 示例。这轮是指定参数的数值集成测试：使用原文件的数值坐标，坐标标签设为 input coordinate unit，不假定深度单位、年龄或沉积速率。请导入附件，使用 acycle_analyze 在 MATLAB 中执行：线性去趋势，MTM NW=2，nfft=16384，evolution=false，Gaussian 带通 filter_band=[0.02,0.04]（频率为每原始坐标单位的周期数）。其余选项沿用默认。请返回 run_id、完整输入 SHA-256、输入/处理行数、滤波图和主要诊断；这不是天文周期证据。不联网，不额外视觉审查。',attachment},
  {id:'rerun',prompt:'继续上一轮的 Newark MATLAB 分析，只把带通频带改为 [0.02,0.05]；使用 acycle_rerun，其他有效设置全部保留，原结果也要保留。返回新旧 run_id、确认仍使用同一原始输入，并给出新滤波图。不要重新导入或联网，不额外视觉审查。'},
]
try {
  await harness.start()
  receipt.initialized=true
  const session=harness.session()
  receipt.session_id=session.id
  for(const item of cases.filter(c=>stages.has(c.id))){
    const turn={id:item.id,prompt:item.prompt,started_at:new Date().toISOString(),calls:[],results:[],headers:[],event_types:{},usage_events:[]}
    receipt.turns.push(turn)
    const started=Date.now()
    console.log(JSON.stringify({event:'turn_started',case:item.id}))
    const input=[{type:'text',text:item.prompt},...(item.attachment?[{type:'file',attachment:item.attachment}]:[])]
    // Keep retrieved page text out of the MATLAB analysis conversation.
    const activeSession=item.id==='search'?harness.session():session
    const result=await activeSession.run(input,{onNotification(notification){
      if(notification.method!=='session.event')return
      const event=notification.params.event
      turn.event_types[event.type]=(turn.event_types[event.type]??0)+1
      if(event.type==='request/header')turn.headers.push({config:event.data.header?.config,tools:(event.data.header?.tools??[]).map(t=>t.name??t.function?.name)})
      if(event.type==='tool/call'){
        turn.calls.push(event.data)
        console.log(JSON.stringify({event:'tool_call',case:item.id,name:event.data.name}))
        if(turn.calls.length>24){receipt.stop_reason='More than 24 tool calls in one test turn';void harness.close()}
      }
      if(event.type==='tool/result'){
        turn.results.push(event.data)
        const call=turn.calls.find(c=>c.callId===event.data.message?.toolCallId)
        if(event.data.message?.isError&&['acycle_analyze','acycle_interpolate_pro','acycle_rerun'].includes(call?.name)){
          receipt.stop_reason='Scientific tool failed; preserve its diagnostic without retrying'
          void harness.close()
        }
      }
      if(event.data?.usage)turn.usage_events.push({type:event.type,turn:event.data.turn,step:event.data.step,usage:event.data.usage})
    }})
    turn.final_response=result.finalResponse
    turn.finish_reason=result.finishReason
    turn.duration_seconds=(Date.now()-started)/1000
    turn.status='completed'
    const successful=name=>turn.calls.some(c=>c.name===name&&turn.results.some(r=>r.message?.toolCallId===c.callId&&!r.message?.isError))
    turn.tool_errors=turn.results.filter(r=>r.message?.isError).length
    if(item.id==='connection')turn.checks={expected_ack:result.finalResponse.trim()==='OPENAI_HARNESS_OK',no_tools:turn.calls.length===0}
    if(item.id==='search')turn.checks={search_succeeded:successful('web_search'),source_link:/https?:\/\//i.test(result.finalResponse),no_tool_errors:turn.tool_errors===0}
    if(item.id==='interpolation')turn.checks={import_succeeded:successful('acycle_import_attachment'),capabilities_succeeded:successful('acycle_capabilities'),matlab_interpolation_succeeded:successful('acycle_interpolate_pro'),no_tool_errors:turn.tool_errors===0}
    if(item.id==='newark')turn.checks={import_succeeded:successful('acycle_import_attachment'),matlab_analysis_succeeded:successful('acycle_analyze'),sha256_reported:result.finalResponse.includes(receipt.fixture.sha256),no_tool_errors:turn.tool_errors===0}
    if(item.id==='rerun')turn.checks={rerun_succeeded:successful('acycle_rerun'),no_reimport:!turn.calls.some(c=>c.name==='acycle_import_attachment'),no_tool_errors:turn.tool_errors===0}
    await checkpoint()
    console.log(JSON.stringify({event:'turn_completed',case:item.id,duration_seconds:turn.duration_seconds,checks:turn.checks,answer:turn.final_response}))
  }
  receipt.status=receipt.turns.every(t=>Object.values(t.checks).every(Boolean))?'completed':'checks_failed'
}catch(error){receipt.status='failed';receipt.errors.push(String(error?.stack??error));console.log(redact({event:'failed',error:String(error?.stack??error)}))}
finally{
  try{await harness.close()}catch(error){receipt.errors.push(String(error));receipt.status='failed'}
  receipt.finished_at=new Date().toISOString()
  try{receipt.wire=String(await readFile(wireFile)).trim().split('\n').filter(Boolean).map(line=>JSON.parse(line))}catch{}
  const manifest={origin:'live_model_tool_calls',workspace,acycle_root:join(addon,'runtime/menu/upstream/master'),cases:{}}
  for(const turn of receipt.turns){
    const wanted={interpolation:'acycle_interpolate_pro',newark:'acycle_analyze',rerun:'acycle_rerun'}[turn.id]
    if(!wanted)continue
    const call=turn.calls.find(c=>c.name===wanted)
    const result=turn.results.find(r=>r.message?.toolCallId===call?.callId&&!r.message?.isError)
    for(const block of result?.message?.content??[]){
      if(block.type!=='text')continue
      try{const run=JSON.parse(block.text);if(run.status==='completed'&&run.run_id)manifest.cases[turn.id]=run}catch{}
    }
  }
  await save('grading-manifest.json',manifest)
  await checkpoint()
  console.log(JSON.stringify({event:'finished',status:receipt.status,receipt:join(output,'receipt.json')}))
}
if(receipt.status!=='completed')process.exitCode=1
