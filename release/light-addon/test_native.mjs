// Exercise the unchanged native plugin through the pinned official tool executor.
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {dirname, join, resolve} from 'node:path'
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
const {default: Web} = await load('@deepseek-ai/dsh-web')
const WebTool = await load('@deepseek-ai/dsh-tool-web')
const HttpFetch = await load('@deepseek-ai/dsh-web-fetch-http')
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
  assert.equal(ctx.tools.schemas().length, 25)
  const patch = JSON.parse(await readFile(join(dirname(resolve(pluginArg)), 'cordis.patch.yml'), 'utf8'))
  const webRow = patch[0].insert[0].config.plugins.find(p => p.id === 'acycle-web')
  assert.equal(webRow.name, '@deepseek-ai/dsh-tool-web')
  await ctx.plugin(Web, {searchProvider: 'fixture-search', fetchProvider: 'http'})
  const searched = []
  ctx.web.registerSearchProvider({id: 'fixture-search', available: () => true,
    async search(request) {
      searched.push(request.query)
      return {sources: [{url: 'https://acycle.org/', title: 'Controlled routing fixture'}], truncated: false}
    }})
  await ctx.plugin(HttpFetch, {maxResponseBytes: 2000000, maxBodyChars: 100000,
    timeoutMs: 30000, maxRedirects: 5, userAgent: 'acycle-addon-ci'})
  await ctx.plugin(WebTool, {searchMaxResults: 10, searchMaxQueries: 10, searchSummaryMaxChars: 800,
    fetchTimeoutMs: 30000, searchTimeoutMs: 60000, fetchMaxOutputChars: 200000, ...webRow.config})
  const schemas = ctx.tools.schemas()
  assert.equal(schemas.length, 27)
  for (const name of ['acycle_compare', 'acycle_report_age_model', 'acycle_import_attachment', 'web_search', 'web_fetch']) assert.ok(schemas.some(s => s.name === name))
  async function call(name, args, expectError = false) {
    const signal = new AbortController().signal
    const toolSet = version === '0.2.1-rc.3' ? undefined : await ctx.tools.resolve({
      modelSelection: {provider: 'fixture-search', model: 'fixture'}, signal})
    let outcome
    try {
      outcome = await ctx.tools.execute(version === '0.2.1-rc.3'
        ? {callId: name + '-test', name, arguments: args, signal}
        : {calls: [{type: 'tool-call', id: name + '-test', name, arguments: JSON.stringify(args)}], signal, toolSet})
    } finally { toolSet?.dispose() }
    const result = version === '0.2.1-rc.3' ? outcome : outcome.results[0].result
    assert.equal(result.isError, expectError, JSON.stringify(result))
    return result
  }
  const result = await call('acycle_menu_catalog', {query: 'swa'})
  assert.match(JSON.stringify(result.value).toLowerCase(), /swa/)
  const external = join(folder, 'state', 'external-input.txt')
  await writeFile(external, '0 1\n1 2\n')
  const invalid = await call('acycle_gui_open', {feature: 'filter', input_path: external}, true)
  assert.match(JSON.stringify(invalid), /ACYCLE_INPUT_OUTSIDE_WORKSPACE/)
  assert.doesNotMatch(JSON.stringify(invalid), /Traceback/)
  const capabilities = await call('acycle_capabilities', {})
  assert.match(JSON.stringify(capabilities), /desktop_connected/)
  await call('web_search', {queries: ['Newark routing test']})
  assert.deepEqual(searched, ['Newark routing test'])
  let publicFetch = false
  if (process.env.ACYCLE_TEST_PUBLIC_FETCH === '1') {
    const page = await call('web_fetch', {url: 'https://example.com/'})
    assert.match(JSON.stringify(page.value), /Example Domain/)
    publicFetch = true
  }
  const report = {status: 'passed', official_tools_version: version, native_tools: 25,
    total_preset_tools: 27, web_search_routing: 'controlled-provider-passed',
    public_http_fetch: publicFetch, paid_search_or_credentials_tested: false,
    structured_gui_failure_and_recovery: true,
    catalog_query: 'swa', matlab_executed: false, model_api_executed: false, desktop_app_tested: false}
  await writeFile(reportArg, JSON.stringify(report, null, 2) + '\n')
  console.log(JSON.stringify(report))
} finally { await ctx.fiber.dispose() }
