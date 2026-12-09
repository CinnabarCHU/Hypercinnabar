// Offline regression test. Uses dummy values only; no API or MATLAB calls.
import assert from 'node:assert/strict'
import { mkdtemp, writeFile, chmod, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { parseArgs } from 'node:util'
const {values}=parseArgs({options:{plugin:{type:'string'}}})
const {runBridge}=await import(pathToFileURL(resolve(values.plugin)))
const root=await mkdtemp(join(tmpdir(),'acycle-credential-test-'))
const saved={OPENAI_API_KEY:process.env.OPENAI_API_KEY,DEEPSEEK_API_KEY:process.env.DEEPSEEK_API_KEY}
const tokens=['dummy-openai-env','dummy-deepseek-env','dummy-openai-override','dummy-deepseek-override']
try {
  const worker=join(root,'worker')
  await writeFile(worker,'#!/usr/bin/env python3\nimport os,json,sys\nr=json.load(sys.stdin)\nvalue={"openai_present":"OPENAI_API_KEY" in os.environ,"deepseek_present":"DEEPSEEK_API_KEY" in os.environ,"echo":r["echo"]}\nif r.get("fail"): value.update(status="failed",error=r["echo"])\nprint(json.dumps(value))\nsys.exit(1 if r.get("fail") else 0)\n')
  await chmod(worker,0o700)
  process.env.OPENAI_API_KEY=tokens[0]
  process.env.DEEPSEEK_API_KEY=tokens[1]
  const options={python:worker,environment:{OPENAI_API_KEY:tokens[2],DEEPSEEK_API_KEY:tokens[3]}}
  const result=await runBridge({echo:tokens},options)
  assert.equal(result.openai_present,false)
  assert.equal(result.deepseek_present,false)
  assert.deepEqual(result.echo,Array(4).fill('[REDACTED]'))
  await assert.rejects(runBridge({echo:tokens,fail:true},options),error=>{
    assert(tokens.every(token=>!error.message.includes(token)))
    assert(error.message.includes('[REDACTED]'))
    return true
  })
  console.log(JSON.stringify({status:'passed',checks:['inherited credentials removed','override credentials removed','success output redacted','structured error redacted']}))
} finally {
  for(const [key,value] of Object.entries(saved))value===undefined?delete process.env[key]:process.env[key]=value
  await rm(root,{recursive:true,force:true})
}
