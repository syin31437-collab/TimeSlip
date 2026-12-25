import test from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { runInNewContext } from 'node:vm'
import { apply } from '../integrations/dsh/index.js'

async function setup(t) {
  const dir = mkdtempSync(join(tmpdir(), 'ts-locale-'))
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  async function boot() {
    const settings = {}
    let rpc, handler
    const ctx = {
      profileContext: { dir },
      inject: (_, init) =>
        init({
          connection: {
            rpc: {
              handle: (path, fn) => {
                assert.equal(path, '/timeslip')
                rpc = fn
              },
            },
          },
        }),
      get: () => ({
        describe: ({ redactSecrets }) => {
          assert.ok(redactSecrets)
          return [{ ns: 'locale', value: settings }]
        },
      }),
      agents: { list: () => [] },
      tools: { guard() {} },
      on() {},
      effect() {},
      commands: {
        register: (cmd) => {
          handler = cmd.handler
        },
      },
    }
    const agent = { status: 'idle', runMaintenance: (fn) => fn() }
    await apply(ctx)
    const signal = new AbortController().signal
    const call = (rawInput) => handler({ agent, rawInput, signal })
    const notify = (value, kind = 'owner') => rpc('locale', value, signal, { principal: { kind } })
    return { call, notify, settings }
  }
  return boot
}

test('DSH follows the host, validates language messages and persists an override outside chat history', async (t) => {
  const boot = await setup(t)
  const { call, notify, settings } = await boot()
  assert.equal((await notify('zh')).ok, true)
  assert.equal((await notify('en', 'guest')).ok, false)
  assert.equal((await notify('../en')).ok, false)
  assert.match((await call('help')).text, /列出受保护的轮次/)
  settings.preference = 'de'
  assert.match((await call('help')).text, /List protected turns/)
  settings.preference = 'zh-Hans'
  assert.match((await call('lang')).text, /跟随 DSH/)
  assert.match((await call('lang en')).text, /English/)
  assert.equal((await call('lang invalid')).kind, 'error')
  const other = await boot()
  other.settings.preference = 'zh'
  assert.match((await other.call('help')).text, /List protected turns/)
  assert.match((await other.call('lang auto')).text, /跟随 DSH/)
  assert.match((await other.call('help')).text, /列出受保护的轮次/)
})

test('DSH Web client uses the classic loader, only sends the resolved locale, and resends after reconnect', () => {
  let plugin,
    sync,
    cleanup,
    active = 'zh-CN',
    connection = 'connected'
  const events = []
  const window = {
    __ModuleLoader__: {
      load(entry) {
        assert.equal(entry.id, 'dsh-timeslip')
        plugin = entry.factory()
      },
    },
  }
  runInNewContext(readFileSync(new URL('../integrations/dsh/client.js', import.meta.url), 'utf8'), {
    window,
    AbortController,
  })
  const subscribe = (fn) => {
    sync = fn
    return () => {}
  }
  plugin.apply({
    effect: (setup) => {
      cleanup = setup()
    },
    locale: { subscribe, getSnapshot: () => ({ active }) },
    get: () => ({
      state: { subscribe, getSnapshot: () => connection },
      rpc: {
        call: async (path, method, data, signal) => {
          events.push([path, method, data, signal])
        },
      },
    }),
  })
  sync()
  active = 'en-GB'
  sync()
  connection = 'closed'
  sync()
  connection = 'connected'
  sync()
  cleanup()
  assert.deepEqual(
    events.map((row) => row.slice(0, 3)),
    ['zh', 'en', 'en'].map((lang) => ['/timeslip', 'locale', lang]),
  )
  assert.ok(events[0][3].aborted)
})
