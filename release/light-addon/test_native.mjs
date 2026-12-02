// Exercise the unchanged native plugin through the pinned official tool executor.
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {join, resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {readFile, writeFile} from 'node:fs/promises'

const [runtimeArg, folderArg, pluginArg, reportArg] = process.argv.slice(2)
const runtime = resolve(runtimeArg), folder = resolve(folderArg)
const require = createRequire(join(runtime, 'package.json'))
const load = async name => import(pathToFileURL(require.resolve(name)).href)
const {Context, Service} = await load('@deepseek-ai/cordis')
const {default: Tools} = await load('@deepseek-ai/dsh-tools')
const {default: SystemPrompt} = await load('@deepseek-ai/dsh-system-prompt')
const {default: Skills} = await load('@deepseek-ai/dsh-skill')
const version = JSON.parse(await readFile(join(runtime, 'node_modules/@deepseek-ai/dsh-tools/package.json'), 'utf8')).version
// 0.2.1 includes the native executor in Tools; 0.2.2 separates its provider.
const Executor = version === '0.2.1-rc.3' ? null : await load('@deepseek-ai/dsh-tool-executor-native')
const plugin = await import(pathToFileURL(resolve(pluginArg)).href)
const config = JSON.parse(await readFile(join(folder, 'state/native-plugin.json'), 'utf8')).config
class Workspace extends Service {
  constructor(ctx) { super(ctx, 'workingDirectory') }
  async ensure() { return config.workspace }
}
const ctx = new Context()
try {
  for (const service of [SystemPrompt, Tools, Executor, Skills, Workspace].filter(Boolean)) await ctx.plugin(service)
  await ctx.plugin(plugin, config)
  const schemas = ctx.tools.schemas()
  assert.equal(schemas.length, 24)
  assert.ok(schemas.some(s => s.name === 'acycle_import_attachment'))
  const signal = new AbortController().signal
  const outcome = await ctx.tools.execute(version === '0.2.1-rc.3'
    ? {callId: 'catalog-test', name: 'acycle_menu_catalog', arguments: {query: 'swa'}, signal}
    : {calls: [{type: 'tool-call', id: 'catalog-test',
      name: 'acycle_menu_catalog', arguments: JSON.stringify({query: 'swa'})}], signal})
  const result = version === '0.2.1-rc.3' ? outcome : outcome.results[0].result
  assert.equal(result.isError, false, JSON.stringify(result))
  assert.match(JSON.stringify(result.value).toLowerCase(), /swa/)
  const report = {status: 'passed', official_tools_version: version, native_tools: 24,
    catalog_query: 'swa', matlab_executed: false, model_api_executed: false, desktop_app_tested: false}
  await writeFile(reportArg, JSON.stringify(report, null, 2) + '\n')
  console.log(JSON.stringify(report))
} finally { await ctx.fiber.dispose() }
