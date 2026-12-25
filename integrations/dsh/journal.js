// The host owns persistence. Each saved tool result belongs to one session prefix.
// Use no model-controlled paths on the host, including when opening a stored fork.
export const TOOL = 'timeslip'
const mutations = new Set(['write', 'remove', 'remember', 'forget'])
export const operations = ['state', 'read', ...mutations]

function validate(op, key, value) {
  if (!operations.includes(op)) throw Error('Unknown TimeSlip action')
  if (op === 'state') return
  if (
    typeof key !== 'string' ||
    !key ||
    key.length > 160 ||
    key.trim() !== key ||
    /[\x00-\x1f\\:*?"<>|]/.test(key) ||
    key.split('/').some((p) => !p || p.startsWith('.'))
  )
    throw Error('Expected a simple relative name')
  if (op === 'write' || op === 'remember') {
    if (
      typeof value !== 'string' ||
      value.includes('\0') ||
      Buffer.byteLength(value) > (op === 'write' ? 131072 : 4096)
    )
      throw Error('Expected text up to 128 KiB per file or 4 KiB per note')
  }
}

function update(state, { op, key, value }) {
  validate(op, key, value)
  if (op === 'write') state.files[key] = value
  if (op === 'remove') delete state.files[key]
  if (op === 'remember') state.memory[key] = value
  if (op === 'forget') delete state.memory[key]
}

// Session forks inherit the inbox at the cut. An input queued before the
// preceding turn finished would otherwise follow the user into the fork.
export function replay(events) {
  const files = Object.create(null),
    memory = Object.create(null),
    turns = []
  const commands = new Map()
  let active = false,
    boundary,
    step,
    pending = 0
  for (const { type, data, seq } of events) {
    if (type === 'agent/inbox/spliced') pending += data.inserted.length - (data.removedCount ?? 0)
    if (type === 'command/run' && data.name === 'slip')
      commands.set(data.commandId, (data.args ?? '').trim())
    if (type === 'command/done' && data.kind === 'success') {
      const action = commands.get(data.commandId)
      if (action === 'on' && !active) {
        active = true
        boundary = pending === 0 ? seq : null
        turns.length = 0
      }
      if (action === 'off') active = false
    }
    if (!active) continue
    if (type === 'turn/start') step = { cut: boundary, prompts: [] }
    if (type === 'user/message' && data.source?.kind === 'user' && step) {
      const text = data.content
        .filter((b) => b.type === 'text')
        .map((b) => b.text)
        .join(' ')
      step.prompts.push(text || '[attachment]')
    }
    if (type === 'tool/result' && !data.error && !data.message?.isError) {
      const record = data.meta?.timeslipV1
      if (record && mutations.has(record.op)) update({ files, memory }, record)
    }
    if (type === 'turn/end') {
      if (step?.prompts.length) turns.push(step)
      boundary = pending === 0 ? seq : null
      step = undefined
    }
  }
  return { active, files, memory, turns }
}

export function runTool(state, args) {
  if (!state.active) throw Error('Enable TimeSlip with /slip on first')
  const { op, key, value } = args
  validate(op, key, value)
  if (op === 'state')
    return JSON.stringify({ files: Object.keys(state.files), memory: state.memory })
  if (op === 'read') {
    if (!Object.hasOwn(state.files, key)) throw Error('No such file on this path')
    return state.files[key]
  }
  // Change only the disposable projection. The host commits the actual update
  // as tool/result metadata. A rejected execution leaves no successful receipt.
  update(state, args)
  if (
    Object.keys(state.files).length > 128 ||
    Object.keys(state.memory).length > 64 ||
    Buffer.byteLength(JSON.stringify([state.files, state.memory])) > 4194304
  )
    throw Error('TimeSlip is full. Remove a file or forget a note first.')
  return 'TimeSlip: ' + op + ' ' + key
}

export function receipt({ op, key, value }) {
  if (!mutations.has(op)) return {}
  return { timeslipV1: op === 'write' || op === 'remember' ? { op, key, value } : { op, key } }
}

export function cutBefore(state, index) {
  const row = state.turns[index - 1]
  if (row?.cut === null)
    throw Error('This cut contains queued input. Choose an earlier protected turn.')
  if (!state.active || !Number.isSafeInteger(index) || !row || !Number.isSafeInteger(row.cut))
    throw Error('Select a protected turn from /slip list')
  return row.cut
}
