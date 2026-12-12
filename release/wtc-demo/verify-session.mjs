// Consume actual MATLAB output from a test run in a temporary official Session.
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join,resolve} from 'node:path'
import {readFile,writeFile,mkdir,mkdtemp,rm,copyFile} from 'node:fs/promises'
import {tmpdir} from 'node:os'
const [runtime,folder,results]=process.argv.slice(2).map(v=>resolve(v))
const req=createRequire(join(runtime,'package.json'))
const load=async name=>import(pathToFileURL(req.resolve('@deepseek-ai/'+name)).href)
const {Context,Service}=await load('cordis')
const {createScope}=await load('dsh-scope')
const plugin=await import(pathToFileURL(join(folder,'index.mjs')).href)
const {attachOutputs,renderResult,deliveryConfig}=await import(pathToFileURL(join(folder,'attachments.mjs')).href)
const version=JSON.parse(await readFile(join(runtime,'node_modules/@deepseek-ai/dsh-tools/package.json'))).version
const batch=version!=='0.2.1-rc.3'
const root=await mkdtemp(join(tmpdir(),'wtc official session '))
const workspace=join(root,'study');await mkdir(workspace)
const ctx=new Context()
const cwd=join(root,'Default Workspace');await mkdir(cwd)
class WD extends Service{constructor(c){super(c,'workingDirectory')}async ensure(){return cwd}}
try{
 for(const [name,options] of [
 ['dsh-system-prompt'],['dsh-tools',batch?{}:{mode:'native'}],...(batch?[['dsh-tool-executor-native']]:[]),
 ['dsh-session'],['dsh-session-query-sqlite',{path:join(root,'sessions.sqlite'),openAt:'never'}],
 ['dsh-session-projection']]){
  const mod=await load(name);await ctx.plugin(mod.default??mod,options)
 }
 if(batch)await ctx.plugin((await load('dsh-agent')).default)
 else ctx.sessionProjections.register((await load('dsh-agent-loop')).turnBoundaryProjectionDefinition)
 await ctx.plugin((await load('dsh-attachment-local')).default,{dshHome:join(root,'dsh')})
 await ctx.plugin((await load('dsh-fs-local')).default,{cwd})
 await ctx.plugin(WD)
 await ctx.plugin(await load('dsh-tool-present'),{maxFiles:8})
 await ctx.plugin(plugin,{...JSON.parse(await readFile(join(folder,'state/native-plugin.json'))).config,workspace})
 const session=ctx.sessions.create('WTC-interactive-check',{meta:{cwd}})
 const agent={id:session.id,session};agent.ctx=createScope(ctx,agent).ctx
 session.append('turn/start',{turn:1})
 assert.ok(ctx.tools.schemas().some(t=>t.name==='acycle_wtc_demo'))
 const run_id='20261212T120000Z-0123456789ab',out=join(workspace,'.acycle/runs',run_id,'outputs')
 await mkdir(out,{recursive:true});const artifacts={}
 for(const k of ['png','svg']){
  artifacts[k]=join(out,'WTC.'+k)
  await copyFile(join(results,'WTC.'+k),artifacts[k])
 }
 ctx.tools.register({name:'verify_delivery',description:'WTC export only',parameters:{},
 output:{schema:{type:'object',additionalProperties:true},render:renderResult},execute:(_,e)=>attachOutputs(ctx,{run_id,artifacts},workspace,e,deliveryConfig())})
 const signal=new AbortController().signal, name='verify_delivery'
 const r=batch?(await ctx.tools.execute({calls:[{type:'tool-call',name,id:'verify-1',arguments:'{}'}],agent,signal})).results[0].result:await ctx.tools.execute({name,callId:'verify-1',arguments:{},agent,signal})
 assert.equal(r.isError,false,JSON.stringify(r).slice(0,400))
 const p=r.value.presentation
 assert.equal(p.delivery.status,'presented',JSON.stringify(p.warnings))
 const files=session.snapshotEvents().filter(e=>e.type==='deliverables/presented').flatMap(e=>e.data.files.map(f=>f.path))
 assert.ok(files.includes(artifacts.svg)&&files.includes(artifacts.png))
 assert.equal(r.content.filter(b=>b.type==='image').length,1)
 assert.equal(r.content.filter(b=>b.type==='file').length,2)
 for(const item of p.files)assert.deepEqual(await readFile(ctx.attachments.fileHostPath(item.attachment)),await readFile(item.path))
 console.log(version,'official Session: one image + PNG and SVG references, presented, byte-identical.')
}finally{await ctx.fiber.dispose();await rm(root,{recursive:true,force:true})}
