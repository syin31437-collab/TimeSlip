import { language, help } from './i18n.js'
import { TOOL, operations, replay, runTool, receipt, cutBefore } from './journal.js'

export const name = 'timeslip'
export const inject = ['commands', 'agents', 'tools', 'sessionController', 'profileContext']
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
  const ui = language(ctx)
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
    const t = ui.text()
    if (!line || line === 'help') return ok(help(t))
    if (/^(lang|language)(\s|$)/.test(line)) {
      const choice = line.replace(/^\S+\s*/, '').toLowerCase()
      if (choice && !['auto', 'en', 'zh'].includes(choice))
        return error(t('Use /slip lang auto|en|zh', '请使用 /slip lang auto|en|zh'))
      if (choice) ui.select(choice)
      return ok(ui.status())
    }
    const state = await history(agent)
    if (line === 'on') {
      protect(agent)
      return ok(
        t(
          'TimeSlip ON · Only managed text and notes. Host files and third-party memory are outside the snapshot.',
          'TimeSlip 已开启 · 仅保护受管文本和专属记忆，不包含宿主文件和第三方记忆。',
        ) +
          '\n' +
          help(t),
      )
    }
    if (line === 'off') {
      release(agent)
      return ok(
        t(
          'TimeSlip OFF · Host tools available. Existing session history remains.',
          'TimeSlip 已关闭 · 宿主工具已恢复，现有聊天记录仍保留。',
        ),
      )
    }
    if (!state.active || !protectedAgents.has(agent))
      return error(t('Run /slip on first', '请先运行 /slip on'))
    if (line === 'list') {
      const rows = state.turns.map(
        ({ prompts, cut }, i) =>
          i +
          1 +
          '. ' +
          (cut === null ? t('[Queued · unavailable] ', '[排队消息 · 不可用] ') : '') +
          prompts.join(' / ').replace(/\s+/g, ' ').slice(0, 100),
      )
      return ok(
        (rows.join('\n') || t('No protected turns yet', '还没有受保护的轮次')) +
          t('\n/slip fork N → before turn N', '\n/slip fork N → 回到第 N 轮之前另试'),
      )
    }
    if (line === 'state') return ok(runTool(state, { op: 'state' }))
    if (line.startsWith('read '))
      return ok(
        runTool(state, { op: 'read', key: line.slice(5).trim() }) || t('[empty]', '[空文件]'),
      )
    const fork = /^fork\s+([1-9]\d*)$/.exec(line)
    if (!fork) return error(help(t))
    const atSeq = cutBefore(state, Number(fork[1]))
    signal.throwIfAborted()
    const { sessionId } = await ctx.sessionController.fork({ sessionId: agent.session.id, atSeq })
    const title =
      'TimeSlip · ' +
      t('before turn ' + fork[1], '第 ' + fork[1] + ' 轮之前') +
      ' · ' +
      sessionId.slice(-6)
    try {
      await ctx.sessionController.rename({ sessionId, title })
    } catch {
      return ok(
        t('New attempt created. Find it in the sidebar · ', '已创建新尝试，请在侧栏查找 · ') +
          sessionId,
      )
    }
    return ok(
      t(
        'Original kept. Open this attempt in the sidebar · ',
        '已保留原对话。请在侧栏打开新尝试 · ',
      ) +
        title +
        '\n' +
        sessionId,
    )
  }

  ctx.commands.register({
    name: 'slip',
    definitionId: 'dsh-timeslip/slip',
    description: 'TimeSlip · /slip help · /slip lang auto|en|zh',
    input: { hint: 'on | list | fork N | state | read NAME | off | lang' },
    async handler({ agent, rawInput, signal }) {
      if (agent.status !== 'idle')
        return error(ui.text()('Wait for this turn to finish.', '请等待本轮结束。'))
      try {
        return await agent.runMaintenance(async () => control(agent, rawInput.trim(), signal))
      } catch (e) {
        return error('TimeSlip: ' + ui.text()(String(e.message).slice(0, 180)))
      }
    },
  })
  return Promise.all(
    ctx.agents.list().map(async (agent) => {
      if ((await history(agent)).active) protect(agent)
    }),
  ).then(() => undefined)
}
