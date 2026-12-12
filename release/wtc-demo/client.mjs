// Execute the built demo through the pinned official tool executor; controlled attachment sink.
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {readFile,writeFile,copyFile,mkdir,access} from 'node:fs/promises'
import {createHash} from 'node:crypto'
import {setTimeout as wait} from 'node:timers/promises'
const dir=process.env.DEMO_ROOT, state=join(dir,'state'), evidence=resolve('wtc-evidence')
const require=createRequire(resolve('release/light-addon/validation-022/package.json'))
const load=async n=>import(pathToFileURL(require.resolve('@deepseek-ai/'+n)).href)
const {Context,Service}=await load('cordis')
const {default:Tools}=await load('dsh-tools')
const {default:System}=await load('dsh-system-prompt')
const Executor=await load('dsh-tool-executor-native')
const config=JSON.parse(await readFile(join(state,'native-plugin.json'))).config
const plugin=await import(pathToFileURL(join(dir,'index.mjs')).href)
const ctx=new Context()
const digest=b=>createHash('sha256').update(b).digest('hex')
class Attachments extends Service{
 constructor(c){super(c,'attachments')}
 async saveFile({data,name}){return {id:digest(data),name,bytes:data.length}}
 async saveImage({data,name,mediaType}){assert.equal(mediaType,'image/png');return {id:digest(data),name,mediaType,bytes:data.length}}
}
async function call(args){
 const signal=new AbortController().signal
 const toolSet=await ctx.tools.resolve({modelSelection:{provider:'deepseek',model:'deepseek-flash'},signal})
 try{
  const result=(await ctx.tools.execute({calls:[{type:'tool-call',id:'wtc-'+Date.now(),name:'acycle_wtc_demo',arguments:JSON.stringify(args)}],signal,toolSet})).results[0].result
  assert.ok(!result.isError,JSON.stringify(result).slice(0,450))
  const v=result.value
  console.log('Result:',v.dataset,v.action,v.window,v.figure,v.n,v.median_R2,v.visible)
  assert.ok(v.visible && v.presentation.images.length===1)
  const svg=await readFile(v.artifacts.svg)
  assert.ok(v.presentation.files.some(f=>f.key==='svg' && f.attachment.id===digest(svg)))
  assert.ok(v.presentation.display_markdown.includes('WTC.svg') && v.presentation.display_markdown.includes('WTC.png'))
  assert.ok(svg.includes('<svg') && (svg.includes('<path') || svg.includes('<polyline')))
  return v
 }finally{toolSet.dispose()}
}
try{
 for(const svc of [Tools,System,Executor,Attachments])await ctx.plugin(svc)
 await ctx.plugin(plugin,config)
 assert.ok(ctx.tools.schemas().some(t=>t.name==='acycle_wtc_demo'))
 for(let i=0;i<480;i++){if(await access(join(state,'desktop.json')).then(()=>true,()=>false))break;await wait(1000)}
 const plan=JSON.parse(await readFile('wtc-plan.json'))
 const c=await call({action:'run',dataset:'china'})
 assert.ok(c.n===641 && Math.abs(c.median_R2-.9003507)<1e-5)
 await mkdir(evidence,{recursive:true})
 await copyFile(c.artifacts.png,join(evidence,'China.png'))
 const a=await call(plan.args)
 assert.ok(a.n===2601 && Math.abs(a.median_R2-.8632489)<1e-5 && a.arrows)
 for(const k of ['svg','png'])await copyFile(a.artifacts[k],join(evidence,'WTC.'+k))
 const b=await call({action:'restyle',min_period:10,max_period:100,palette:'turbo',arrows:false})
 assert.equal(b.figure,a.figure);assert.equal(b.window,a.window);assert.equal(b.median_R2,a.median_R2)
 assert.equal(b.min_period,10);assert.equal(b.max_period,100);assert.equal(b.arrows,false)
 const last=await call({action:'export'})
 assert.equal(last.figure,a.figure);assert.equal(last.arrows,false)
 await copyFile(b.artifacts.png,join(evidence,'restyle.png'))
 await writeFile(join(evidence,'verification.json'),JSON.stringify({model:plan.mode,first:a.median_R2,sameWindow:true,svgMatched:true,preview:true,attachmentSink:'controlled'},null,2))
 await writeFile(join(state,'client.ok'),'1')
}finally{await writeFile(join(state,'client.done'),'1');await ctx.fiber.dispose()}
