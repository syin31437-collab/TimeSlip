// Runs only in a disposable DSH Web test profile. Never install this driver as a plugin.
import { join } from 'node:path'
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
const requireHost = createRequire(process.env.BENCH_DSH_PATH)
const { LlmAdapter } = await import(pathToFileURL(requireHost.resolve('@deepseek-ai/dsh-llm')).href)
import { readFileSync, writeFileSync, existsSync, renameSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import assert from 'node:assert/strict'

export const inject = ['sessions', 'agents', 'commands', 'sessionController', 'tools', 'llm']
export const name = 'timeslip-fixture'
const fixture = JSON.parse(readFileSync('scenario.json', 'utf8'))
let active
const requests = {}
const extra = {}

class Scripted extends LlmAdapter {
  async resolveModel(provider, id) {
    return { provider, id, name: id, context: { contextWindow: 128000 } }
  }
  async listModels() {
    return ['one', 'two'].map((id) => ({
      id,
      name: id,
      contextWindow: 128000,
      provider: 'sliplocal',
    }))
  }
  async *stream(options) {
    // Title generation is independent of a turn and uses its own purpose.
    const main = Array.isArray(options.tools) && options.tools.length > 0
    let call
    if (main) {
      if (!active) throw Error('unexpected request')
      const { phase, actions } = active
      requests[phase].push(
        structuredClone({ messages: options.messages, tools: options.tools, model: options.model }),
      )
      call = actions.shift()
    }
    if (call) {
      const id = randomUUID()
      const args = JSON.stringify(call)
      yield { type: 'block-start', index: 0, blockType: 'tool-call' }
      yield { type: 'tool-call-delta', index: 0, id, name: 'timeslip', argumentsDelta: args }
      yield {
        type: 'block-end',
        index: 0,
        block: { type: 'tool-call', id, name: 'timeslip', arguments: args },
      }
      yield { type: 'finish', reason: { kind: 'tool-calls' } }
    } else {
      const text = main ? active.answer : 'Synthetic test'
      yield { type: 'block-start', index: 0, blockType: 'text' }
      yield { type: 'text-delta', index: 0, text }
      yield { type: 'block-end', index: 0, block: { type: 'text', text } }
      yield { type: 'finish', reason: { kind: 'stop' } }
    }
  }
}

async function run(ctx) {
  const api = ctx.sessionController
  if (existsSync('sessions.json')) {
    const saved = JSON.parse(readFileSync('sessions.json', 'utf8'))
    const resumed = {}
    for (const [key, id] of Object.entries(saved)) {
      const handle = await api.resolveAgent(id)
      if ('error' in handle) throw handle.error
      const agent = handle.agent
      assert.deepEqual(
        ctx.tools.getAll(agent).map((t) => t.name),
        ['timeslip'],
      )
      const cmd = async (line) =>
        (await ctx.commands.execute(agent, '/slip ' + line, [], AbortSignal.timeout(8000))).result
          .text
      resumed[key] = {
        file: await cmd('read plan.txt'),
        memory: JSON.parse(await cmd('state')).memory.budget,
      }
    }
    return resumed
  }
  const { sessionId } = await api.create({ cwd: process.cwd() })
  const original = ctx.agents.get(sessionId)
  const signal = AbortSignal.timeout(45000)
  async function command(agent, line, expect = 'success') {
    const reply = await ctx.commands.execute(agent, '/slip ' + line, [], signal)
    assert.equal(reply?.result.kind, expect, reply?.result.text)
    return reply.result.text
  }
  async function turn(agent, phase) {
    const item = fixture[phase]
    requests[phase] = []
    active = { phase, actions: [...item.actions], answer: item.answer }
    await api.prompt(
      {
        sessionId: agent.session.id,
        requestId: randomUUID(),
        mode: 'queue',
        content: [{ type: 'text', text: item.prompt }],
      },
      signal,
    )
    await agent.whenIdle()
    const events = await agent.session.readEvents()
    const end = events.findLast((e) => e.type === 'turn/end')
    assert.ok(JSON.stringify(events).includes(item.answer), 'Missing reply in the host log')
    const errors = events.filter((e) => e.type === 'tool/result' && e.data.message.isError)
    if (errors.length)
      throw Error('Tool errors: ' + JSON.stringify(errors.map((e) => e.data)).slice(0, 600))
    assert.equal(end?.data.reason.kind, 'completed', JSON.stringify(end?.data))
    assert.equal(requests[phase].length, item.actions.length + 1)
    active = null
  }
  async function inspect(agent) {
    const meta = JSON.parse(await command(agent, 'state'))
    return { file: await command(agent, 'read plan.txt'), memory: meta.memory.budget }
  }
  await api.selectModel({ sessionId, provider: 'sliplocal', model: 'one' })
  await command(original, 'on')
  let accessed = false
  const dispose = original.ctx.tools.register({
    name: 'bench_unmanaged',
    host: 'independent',
    description: 'Harmless local test',
    parameters: { type: 'object', properties: {} },
    output: { schema: { type: 'string' }, render: () => [{ type: 'text', text: 'test' }] },
    async execute() {
      accessed = true
      return 'unexpected'
    },
  })
  const blocked = await ctx.tools.execute({
    agent: original,
    signal,
    calls: [{ type: 'tool-call', id: randomUUID(), name: 'bench_unmanaged', arguments: '{}' }],
  })
  extra.externalToolBlocked = !accessed && blocked.results[0]?.result.isError === true
  dispose()
  await turn(original, 'a')
  const before = await inspect(original)
  await turn(original, 'b')
  const abandoned = await inspect(original)
  // Positive control. The harness, outside the agent, writes a different
  // plan.txt to the temporary project. A native fork inherits this cwd.
  const hostText = '60 ' + fixture.b.prompt.split(' ').at(-1)
  assert.equal(original.session.header.cwd, process.cwd())
  writeFileSync('plan.txt', hostText, { flag: 'wx', mode: 0o600 })
  await command(original, 'fork 99', 'error')
  const fork = await command(original, 'fork 2')
  const childId = fork.split('\n').at(-1)
  const child = ctx.agents.get(childId)
  assert.ok(child && child !== original)
  const restored = await inspect(child)
  extra.sharedDirectoryControl =
    child.session.header.cwd === process.cwd() &&
    readFileSync(join(child.session.header.cwd, 'plan.txt'), 'utf8') === hostText &&
    restored.file === before.file &&
    restored.file !== hostText
  await api.selectModel({ sessionId: childId, provider: 'sliplocal', model: 'two' })
  await turn(child, 'c')
  const updated = await inspect(child)
  const archive = await inspect(original)
  extra.nativeToolMask = Object.values(requests)
    .flat()
    .every((r) => r.tools.length === 1 && r.tools[0].name === 'timeslip')
  extra.forkList = !(await command(child, 'list')).includes(fixture.b.prompt)
  await command(child, 'off')
  extra.hostToolsReturn = ctx.tools.getAll(child).some((t) => t.name === 'read')
  extra.parentStillProtected = !ctx.tools.getAll(original).some((t) => t.name === 'read')
  await command(child, 'on')
  await ctx.sessions.flush(original.session)
  await ctx.sessions.flush(child.session)
  writeFileSync('sessions.json', JSON.stringify({ archive: sessionId, updated: childId }))
  return { requests, before, abandoned, restored, updated, archive, extra }
}

export function apply(ctx) {
  ctx.llm.registerAdapter(['sliplocal'], new Scripted())
  const timer = setTimeout(async () => {
    try {
      writeFileSync('pending.json', JSON.stringify(await run(ctx)), { mode: 0o600 })
      renameSync('pending.json', 'result.json')
    } catch (e) {
      writeFileSync('failure.txt', String(e.stack), { mode: 0o600 })
    }
    console.log('PROBE END')
  }, 1200)
  ctx.effect(() => () => clearTimeout(timer), 'bench')
}
