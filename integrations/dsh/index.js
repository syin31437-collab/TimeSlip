import { TOOL, operations, replay, runTool, receipt, cutBefore } from './journal.js'

export const name = 'timeslip'
export const inject = ['commands', 'agents', 'tools', 'sessionController']
const help = [
  '/slip on  开启保护 · Start in a new chat. Only the TimeSlip tool is available.',
  '/slip list  回档点 · List protected user turns',
  '/slip fork 2  从第 2 轮之前另试 · Open the named copy in the sidebar',
  '/slip state  查看文件与记忆 · Files and memory',
  '/slip read plan.txt  读取文本 · Show one file',
  '/slip off  停止保护 · Restore host tools. External state can reappear.',
].join('\n')
const ok = (text) => ({ kind: 'success', text })
const error = (text) => ({ kind: 'error', text })
const history = async (agent) => replay(await agent.session.readEvents())
const tool = {
  name: TOOL,
  host: 'independent',
  description:
    'Use this branch-local store for all notes and UTF-8 text files. state lists files and notes. read/write/remove use key as a relative filename. remember/forget use a note key. write and remember require value. No host files, shell, network or other sessions. Read after writes in a later step.',
  parameters: {
    type: 'object',
    additionalProperties: false,
    required: ['op'],
    properties: {
      op: { type: 'string', enum: operations },
      key: { type: 'string', description: 'Relative filename or memory key' },
      value: { type: 'string', description: 'Text to save' },
    },
  },
  output: {
    schema: { type: 'string' },
    render: (_, text) => [{ type: 'text', text }],
    presentationMeta: (args) => receipt(args),
  },
  async execute(args, exec) {
    if (!exec.agent) throw Error('An active session is required')
    exec.signal.throwIfAborted()
    return runTool(await history(exec.agent), args)
  },
}

// An agent can own local tools (e.g. computer use) that its inherited
// allow-list cannot hide. Filter its scoped host view as well as dispatch.
function managedOnly() {
  let root
  return {
    include(source) {
      root = source
      return () => {
        root = undefined
      }
    },
    register() {
      throw Error('TimeSlip has a fixed tool set')
    },
    get(name, viewer) {
      if (name === TOOL && root?.get(name, viewer) === tool) return tool
    },
    getAll(viewer) {
      return this.get(TOOL, viewer) ? [tool] : []
    },
  }
}

export function apply(ctx) {
  const protectedAgents = new Map()
  function release(agent) {
    const cleanup = protectedAgents.get(agent)
    if (!cleanup) return
    protectedAgents.delete(agent)
    cleanup()
  }
  function protect(agent) {
    if (protectedAgents.has(agent)) return
    const scope = agent.ctx.tools
    const disposers = []
    try {
      disposers.push(scope.restrict({ allow: [] }))
      disposers.push(scope.register(tool))
      disposers.push(scope.setHosts(managedOnly()))
      const names = ctx.tools.getAll(agent).map((t) => t.name)
      if (names.length !== 1 || names[0] !== TOOL) throw Error('Use a native DSH tool registry')
      protectedAgents.set(agent, () => disposers.reverse().forEach((fn) => fn()))
    } catch (e) {
      disposers.reverse().forEach((fn) => fn())
      throw e
    }
  }
  ctx.tools.guard((ex) => {
    if (protectedAgents.has(ex.agent) && (ex.name !== TOOL || ex.definition !== tool))
      return 'TimeSlip: only managed text and memory are available'
  })
  ctx.on('agent/created', async ({ agent }) => {
    if ((await history(agent)).active) protect(agent)
  })
  ctx.on('agent/disposed', ({ agent }) => release(agent))
  ctx.effect(
    () => () => {
      for (const agent of protectedAgents.keys()) release(agent)
    },
    'TimeSlip scopes',
  )

  async function control(agent, line, signal) {
    const state = await history(agent)
    if (!line || line === 'help') return ok(help)
    if (line === 'on') {
      protect(agent)
      return ok(
        'TimeSlip ON · 已开启。Only managed text and notes. Host files and third-party memory are outside the snapshot.\n' +
          help,
      )
    }
    if (line === 'off') {
      release(agent)
      return ok('TimeSlip OFF · Host tools available. Existing session history remains.')
    }
    if (!state.active || !protectedAgents.has(agent)) return error('请先开启 · Run /slip on')
    if (line === 'list') {
      const rows = state.turns.map(
        ({ prompts, cut }, i) =>
          i +
          1 +
          '. ' +
          (cut === null ? '[排队消息 · unavailable] ' : '') +
          prompts.join(' / ').replace(/\s+/g, ' ').slice(0, 100),
      )
      return ok((rows.join('\n') || 'No protected turns yet') + '\n/slip fork N → before turn N')
    }
    if (line === 'state') return ok(runTool(state, { op: 'state' }))
    if (line.startsWith('read '))
      return ok(runTool(state, { op: 'read', key: line.slice(5).trim() }) || '[empty]')
    const fork = /^fork\s+([1-9]\d*)$/.exec(line)
    if (!fork) return error(help)
    const atSeq = cutBefore(state, Number(fork[1]))
    signal.throwIfAborted()
    const { sessionId } = await ctx.sessionController.fork({ sessionId: agent.session.id, atSeq })
    const title = 'TimeSlip · before ' + fork[1] + ' · ' + sessionId.slice(-6)
    try {
      await ctx.sessionController.rename({ sessionId, title })
    } catch {
      return ok('Fork created. Find the new session in the sidebar: ' + sessionId)
    }
    return ok('已保留原对话。请在侧栏打开新尝试 · Open in sidebar: ' + title + '\n' + sessionId)
  }

  ctx.commands.register({
    name: 'slip',
    definitionId: 'dsh-timeslip/slip',
    description: 'TimeSlip · rewind conversation, notes and managed files',
    input: { hint: 'on | list | fork N | state | read NAME | off' },
    async handler({ agent, rawInput, signal }) {
      if (agent.status !== 'idle') return error('Wait for this turn to finish.')
      try {
        return await agent.runMaintenance(async () => control(agent, rawInput.trim(), signal))
      } catch (e) {
        return error('TimeSlip: ' + String(e.message).slice(0, 180))
      }
    },
  })
  return Promise.all(
    ctx.agents.list().map(async (agent) => {
      if ((await history(agent)).active) protect(agent)
    }),
  ).then(() => undefined)
}
