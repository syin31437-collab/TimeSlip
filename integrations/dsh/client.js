// DSH Web loads classic script factories, including on a cold start.
window.__ModuleLoader__.load({
  id: 'dsh-timeslip',
  factory() {
    // Only the resolved language crosses this channel. Commands stay on the host.
    const inject = ['connection', 'locale']

    function apply(ctx) {
      const connection = ctx.get('connection')
      ctx.effect(() => {
        const abort = new AbortController()
        let sent
        function sync() {
          if (connection.state.getSnapshot() !== 'connected') {
            sent = undefined
            return
          }
          const language = /^zh($|[-_])/i.test(ctx.locale.getSnapshot().active) ? 'zh' : 'en'
          if (language === sent) return
          sent = language
          connection.rpc.call('/timeslip', 'locale', language, abort.signal).catch(() => {
            sent = undefined
          })
        }
        const offConnection = connection.state.subscribe(sync)
        const offLocale = ctx.locale.subscribe(sync)
        sync()
        return () => {
          offConnection()
          offLocale()
          abort.abort()
        }
      }, 'TimeSlip language')
    }

    return { inject, apply }
  },
})
