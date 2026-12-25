// Test-only DSH Web driver, launched by live.py under a disposable HOME.
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
import { readFileSync, writeFileSync, existsSync, renameSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import assert from 'node:assert/strict'

const requireHost = createRequire(process.env.BENCH_DSH_PATH)
const { DeepSeekAdapter, resolveAdapterOptions } = await import(
  pathToFileURL(requireHost.resolve('@deepseek-ai/dsh-llm-deepseek')).href
)
const model = 'deepseek-flash'
const baseURL = process.env.TS_URL
assert.match(baseURL, /^http:\/\/127\.0\.0\.1:\d+\/v1$/)
const options = resolveAdapterOptions({
  baseURL,
  thinking: 'disabled',
  reasoningEffort: 'off',
  maxTokens: 1400,
  models: [{ id: model, contextWindow: 128000 }],
})
const fixture = JSON.parse(readFileSync('scenario.json', 'utf8'))
export const inject = ['sessions', 'agents', 'commands', 'sessionController', 'tools', 'llm']
export const name = 'timeslip-live-fixture'

async function run(ctx) {
  const api = ctx.sessionController
  const signal = AbortSignal.timeout(280000)
  async function command(agent, line) {
    const reply = await ctx.commands.execute(agent, '/slip ' + line, [], signal)
    assert.equal(reply.result.kind, 'success', reply.result.text)
    return reply.result.text
  }
  async function inspect(agent) {
    let state = JSON.parse(await command(agent, 'state'))
    return { memory: state.memory, files: { 'plan.txt': await command(agent, 'read plan.txt') } }
  }
  if (existsSync('sessions.json')) {
    const resumed = {}
    for (const [key, id] of Object.entries(JSON.parse(readFileSync('sessions.json', 'utf8')))) {
      const handle = await api.resolveAgent(id)
      if ('error' in handle) throw handle.error
      resumed[key] = await inspect(handle.agent)
    }
    return resumed
  }
  const { sessionId } = await api.create({ cwd: process.cwd() })
  const parent = ctx.agents.get(sessionId)
  async function select(id) {
    await api.selectModel({ sessionId: id, provider: 'sliplocal', model })
  }
  async function turn(agent, key) {
    assert.deepEqual(
      ctx.tools.getAll(agent).map((t) => t.name),
      ['timeslip'],
    )
    await api.prompt(
      {
        sessionId: agent.session.id,
        requestId: randomUUID(),
        mode: 'queue',
        content: [{ type: 'text', text: fixture[key] }],
      },
      signal,
    )
    await agent.whenIdle()
    const events = await agent.session.readEvents()
    const end = events.findLast((e) => e.type === 'turn/end')
    assert.equal(end.data.reason.kind, 'completed', JSON.stringify(end.data))
    const reply = events.findLast((e) => e.type === 'assistant/message')
    return (
      reply?.data.message.content
        .filter((b) => b.type === 'text')
        .map((b) => b.text)
        .join(' ') ?? ''
    )
  }
  await select(sessionId)
  await command(parent, 'on')
  const first = await turn(parent, 'a')
  const before = await inspect(parent)
  const failed = await turn(parent, 'b')
  const abandoned = await inspect(parent)
  const childId = (await command(parent, 'fork 2')).split('\n').at(-1)
  const child = ctx.agents.get(childId)
  await select(childId)
  const restored = await inspect(child)
  const answer = await turn(child, 'c')
  await turn(child, 'd')
  const updated = await inspect(child)
  const archive = await inspect(parent)
  await ctx.sessions.flush(parent.session)
  await ctx.sessions.flush(child.session)
  writeFileSync('sessions.json', JSON.stringify({ archive: sessionId, updated: childId }))
  return {
    before,
    abandoned,
    restored,
    answer,
    updated,
    archive,
    first,
    failed,
    extra: { native_reply_observed: Boolean(answer) },
  }
}
export function apply(ctx) {
  const adapter = new DeepSeekAdapter({
    options: () => options,
    prepareExtensions: async () => ({ fields: {}, accept: async () => {} }),
    discoverModels: async (provider) => [
      { provider, id: model, name: model, contextWindow: 128000 },
    ],
    resolveUserId: () => 'bench',
    resolveAuth: () => ({ headers: { authorization: 'Bearer synthetic-local' } }),
  })
  ctx.llm.registerAdapter(['sliplocal'], adapter)
  const timer = setTimeout(async () => {
    try {
      writeFileSync('pending.json', JSON.stringify(await run(ctx)), { mode: 0o600 })
      renameSync('pending.json', 'result.json')
    } catch (e) {
      writeFileSync('failure.txt', String(e.stack), { mode: 0o600 })
    }
  }, 1300)
  ctx.effect(() => () => clearTimeout(timer), 'bench')
}
