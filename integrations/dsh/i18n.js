import { readFileSync, writeFileSync, renameSync, rmSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import { join } from 'node:path'

const modes = ['auto', 'en', 'zh']
const zhErrors = {
  'Use a native DSH tool registry': '需要 DSH 原生工具注册表',
  'Expected a simple relative name': '请输入简单的相对文件名',
  'No such file on this path': '当前尝试中没有该文件',
  'This cut contains queued input. Choose an earlier protected turn.':
    '这里还有排队中的消息，请选择更早的一轮。',
  'Select a protected turn from /slip list': '请从 /slip list 选择受保护的轮次',
}
const commands = [
  [
    'on',
    'Start protection in a new chat with only the TimeSlip tool',
    '在新聊天中开启保护，只使用 TimeSlip 工具',
  ],
  ['list', 'List protected turns', '列出受保护的轮次'],
  [
    'fork 2',
    'Try again before turn 2, then open the copy in the sidebar',
    '从第 2 轮前另试，在侧栏打开新尝试',
  ],
  ['state', 'Show files and memory', '查看文件与记忆'],
  ['read plan.txt', 'Read a text file', '读取文本文件'],
  [
    'off',
    'Restore host tools. External state can reappear.',
    '恢复宿主工具，外部状态可能重新出现。',
  ],
  ['lang auto|en|zh', 'Follow DSH, use English or use Chinese', '跟随 DSH、英文或简体中文'],
]

export function language(ctx) {
  const file = join(ctx.profileContext.dir, '.timeslip-language')
  let mode = 'auto'
  let browser
  try {
    const value = readFileSync(file, 'utf8').trim()
    if (modes.includes(value)) mode = value
  } catch {
    // A new profile follows DSH.
  }
  ctx.inject(['connection', 'webServer'], (scope) => {
    scope.connection.rpc.handle('/timeslip', async (method, value, signal, peer) => {
      if (
        peer?.principal?.kind !== 'owner' ||
        method !== 'locale' ||
        !['zh', 'en'].includes(value)
      ) {
        return {
          ok: false,
          error: { code: 'timeslip/invalid', message: 'Invalid locale request', details: {} },
        }
      }
      signal.throwIfAborted()
      browser = value
      return { ok: true, value: null }
    })
  })
  function resolve() {
    if (mode !== 'auto') return mode
    // DSH has a durable profile preference. In browser-default mode use
    // the connected owner's resolved language, or the host before connection.
    let preferred
    try {
      preferred = ctx
        .get('settings')
        ?.describe({ redactSecrets: true })
        .find((entry) => entry.ns === 'locale')?.value?.preference
    } catch {
      // Host configuration can be reloading while a command runs.
    }
    return /^zh($|[-_])/i.test(
      preferred || browser || Intl.DateTimeFormat().resolvedOptions().locale,
    )
      ? 'zh'
      : 'en'
  }
  function select(next) {
    if (!modes.includes(next)) throw Error('Use /slip lang auto|en|zh')
    const tmp = file + '.' + randomUUID()
    try {
      writeFileSync(tmp, next, { flag: 'wx', mode: 0o600 })
      renameSync(tmp, file)
      mode = next
    } catch {
      throw Error(text()('Could not save the language setting.', '无法保存语言偏好。'))
    } finally {
      rmSync(tmp, { force: true })
    }
  }
  function text() {
    const zh = resolve() === 'zh'
    return (en, cn) => (zh ? (cn ?? zhErrors[en] ?? en) : en)
  }
  function status() {
    const t = text()
    return (
      t('Language', '语言') +
      ' · ' +
      (mode === 'auto' ? t('Follow DSH', '跟随 DSH') + ' · ' : '') +
      t('English', '简体中文') +
      '  /slip lang auto|en|zh'
    )
  }
  return { text, select, status }
}

export function help(t) {
  return commands.map(([cmd, en, zh]) => '/slip ' + cmd.padEnd(17) + t(en, zh)).join('\n')
}
