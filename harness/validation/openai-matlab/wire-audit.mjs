// Records request settings and HTTP status, never credentials or message bodies.
import { appendFileSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
const originalFetch = globalThis.fetch
const destination = process.env.HARNESS_TEST_WIRE_LOG
const emit = value => { if (destination) appendFileSync(destination, JSON.stringify(value) + '\n') }
globalThis.fetch = async function(input, init) {
  const url = new URL(typeof input === 'string' || input instanceof URL ? input : input.url)
  const tracked = (url.hostname === 'api.openai.com' && url.pathname.endsWith('/responses')) ||
    (url.hostname === 'api.deepseek.com' && url.pathname.startsWith('/v1/tools/'))
  if (!tracked) return originalFetch.call(this, input, init)
  const id = randomUUID()
  let body = {}
  if (typeof init?.body === 'string') { try { body = JSON.parse(init.body) } catch {} }
  emit({ kind: 'request', id, time: new Date().toISOString(), host: url.hostname, path: url.pathname,
    model: body.model, reasoning_effort: body.reasoning?.effort, max_output_tokens: body.max_output_tokens,
    stream: body.stream, tool_count: body.tools?.length,
    tool_schemas:body.tools?.map(t=>({name:t.name,strict:t.strict,required:t.parameters?.required})),
    query: body.query, fetch_url: body.url })
  try {
    const response = await originalFetch.call(this, input, init)
    emit({ kind: 'response', id, time: new Date().toISOString(), status: response.status,
      request_id: response.headers.get('x-request-id') })
    return response
  } catch(error) {
    emit({ kind: 'transport_error', id, name: error.name })
    throw error
  }
}
