import test from 'node:test'
import assert from 'node:assert/strict'
import { replay, cutBefore, receipt, runTool } from '../integrations/dsh/journal.js'

function log() {
  const events = []
  const emit = (type, data = {}) => events.push({ type, data, seq: events.length + 1 })
  const mode = (args, kind = 'success') => {
    const commandId = events.length
    emit('command/run', { commandId, name: 'slip', args })
    emit('command/done', { commandId, kind })
  }
  const start = (text) => {
    emit('turn/start')
    emit('user/message', { source: { kind: 'user' }, content: [{ type: 'text', text }] })
  }
  const result = (value, isError = false) =>
    emit('tool/result', {
      message: { isError },
      meta: receipt({ op: 'write', key: 'plan.txt', value }),
    })
  return { emit, mode, start, result, read: () => replay(events) }
}

test('a failed command or write has no effect', () => {
  const { mode, start, result, emit, read } = log()
  mode('on', 'error')
  assert.equal(read().active, false)
  mode('on')
  start('a')
  result('100')
  result('60', true)
  emit('turn/end')
  mode('off', 'error')
  assert.equal(runTool(read(), { op: 'read', key: 'plan.txt' }), '100')
  assert.equal(cutBefore(read(), 1), 4)
  assert.throws(() => cutBefore(read(), 2))
  mode('off')
  assert.throws(() => runTool(read(), { op: 'state' }))
  mode('on')
  assert.equal(read().turns.length, 0)
  assert.equal(read().files['plan.txt'], '100')
})
test('a native fork cannot inherit a queued future message', () => {
  const { mode, start, emit, read } = log()
  mode('on')
  start('a')
  emit('agent/inbox/spliced', { inserted: [{ id: 'B' }] })
  emit('turn/end')
  emit('agent/inbox/spliced', { removedCount: 1, inserted: [] })
  start('b')
  emit('turn/end')
  start('c')
  emit('turn/end')
  assert.throws(() => cutBefore(read(), 2), /queued input/)
  assert.equal(cutBefore(read(), 3), 10)
})
test('writes are disposable until a successful receipt and never use host paths', () => {
  const { mode, read } = log()
  mode('on')
  const args = { op: 'write', key: 'plan.txt', value: '100' }
  runTool(read(), args)
  assert.equal(read().files['plan.txt'], undefined)
  for (const key of ['../foo', '/etc/foo', 'dir/.env', 'a\\b'])
    assert.throws(() => runTool(read(), { ...args, key }))
  assert.throws(() => runTool(read(), { ...args, value: '文'.repeat(45000) }))
})
