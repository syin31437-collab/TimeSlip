// TimeSlip 2.2 · SDK header and composer. The protected transcript is rendered
// inline. Only a fixed receipt is ever handed to the normal host transcript.
(() => {
  "use strict";
  const Q = window.QwenPaw,
    R = Q.host.React,
    h = R.createElement,
    portal = Q.host.ReactDOM.createPortal,
    id = "timeslip";
  const listeners = new Set(),
    subscribe = (fn) => {
      listeners.add(fn);
      return () => listeners.delete(fn);
    };
  // The QwenPaw SDK loads a single script. Keep labels and preferences
  // separate from the chat state, including messages that look like labels.
  const languageKey = "timeslip.market.language";
  const choices = ["auto", "en", "zh"];
  function storedLanguage(key) {
    try {
      return localStorage.getItem(key);
    } catch {
      return null;
    }
  }
  let temporary = null;
  function preferenceLanguage() {
    const saved = temporary || storedLanguage(languageKey);
    return choices.includes(saved) ? saved : "auto";
  }
  function resolveLanguage(mode) {
    const host = storedLanguage("language") || navigator.language;
    return mode === "auto" ? (/^zh([-_]|$)/i.test(host) ? "zh" : "en") : mode;
  }
  let mode = preferenceLanguage(),
    lang = resolveLanguage(mode);
  function refreshLanguage() {
    const next = preferenceLanguage(),
      resolved = resolveLanguage(next);
    if (mode === next && lang === resolved) return;
    mode = next;
    lang = resolved;
    set({});
  }
  function selectLanguage(next) {
    if (!choices.includes(next)) return;
    try {
      localStorage.setItem(languageKey, next);
      temporary = null;
    } catch {
      temporary = next;
      set({ err: "浏览器无法保存语言偏好，本页仍可使用。" });
    }
    refreshLanguage();
  }
  function languagePicker() {
    return h(
      "label",
      { className: "tm-row tm-between" },
      h("strong", null, tr("语言")),
      h(
        "select",
        {
          className: "tm-btn tm-chip",
          value: mode,
          onChange: (e) => selectLanguage(e.target.value),
          "aria-label": tr("语言"),
        },
        h("option", { value: "auto" }, tr("跟随 QwenPaw")),
        h("option", { value: "en", lang: "en" }, "English"),
        h("option", { value: "zh", lang: "zh-Hans" }, "简体中文"),
      ),
    );
  }
  function tr(label) {
    return lang === "en" && Object.hasOwn(english, label)
      ? english[label]
      : label;
  }
  function branchLabel(name) {
    if (!name) return tr("主线");
    return name.replace(/^(主线|分支|回档前|原主线)(?= \d+$|$)/, tr);
  }
  function promptLabel(row) {
    return row.kind === "import" ? row.q.replace(/^导入 /, tr("导入 ")) : row.q;
  }

  const pref = "timeslip.market.auto.2";
  const auto = () => {
    try {
      return localStorage.getItem(pref) === "1";
    } catch {
      return false;
    }
  };
  const clean = () => ({
    on: false,
    current: "main",
    rev: "",
    branches: [],
    rows: [],
    base: [],
    files: [],
    memory: {},
  });
  let first = null;
  let u = { state: clean(), auto: auto() },
    sent = "",
    since = Date.now(),
    skip = false,
    last = 0,
    epoch = 0,
    hosts = 0;
  const inflight = new Map();
  function set(data) {
    u = { ...u, ...data };
    for (const fn of listeners) fn();
  }
  function scope() {
    const c = Q.chat.composer.read();
    if (!c || c.agentId !== Q.host.getSelectedAgentId()) return null;
    const { chatId, sessionId, agentId } = c;
    return {
      chatId,
      sessionId,
      agentId,
      key: JSON.stringify([agentId, chatId, sessionId]),
    };
  }
  const same = (s) => s?.key === u.s?.key && s?.key === scope()?.key;
  const clock = (t) =>
    new Date(t).toLocaleTimeString(lang, {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    });
  function moment(t) {
    const d = new Date(t),
      m = Math.floor((Date.now() - t) / 60000);
    if (lang === "en") {
      const day =
        d.toDateString() === new Date().toDateString()
          ? ""
          : d.toLocaleDateString("en", { month: "short", day: "numeric" }) +
            " ";
      const [value, unit] =
        m < 60
          ? [m, "minute"]
          : m < 1440
            ? [Math.floor(m / 60), "hour"]
            : [Math.floor(m / 1440), "day"];
      const ago =
        m <= 0
          ? tr("刚刚")
          : new Intl.RelativeTimeFormat("en").format(-value, unit);
      return day + clock(t) + " · " + ago;
    }
    return (
      (d.toDateString() === new Date().toDateString()
        ? ""
        : d.getMonth() + 1 + "月" + d.getDate() + "日 ") +
      clock(t) +
      " · " +
      (m <= 0
        ? "刚刚"
        : m < 60
          ? m + " 分钟前"
          : m < 1440
            ? Math.floor(m / 60) + " 小时前"
            : Math.floor(m / 1440) + " 天前")
    );
  }
  function btn(label, fn, cl = "", disabled = false, props = {}) {
    return h(
      "button",
      {
        type: "button",
        className: "tm-btn " + cl,
        disabled,
        onClick: fn,
        ...props,
      },
      label,
    );
  }
  async function api(s, op, data = {}, signal) {
    if (["turn", "tools", "preview"].includes(op)) {
      const r = await Q.host.fetch("/config/security/tool-guard", {
        headers: { "X-Agent-Id": s.agentId },
        signal,
      });
      if (!r.ok) throw Error("无法确认当前工具权限，请检查 QwenPaw 安全设置。");
      const policy = await r.json();
      if (!Array.isArray(policy.denied_tools))
        throw Error("无法确认当前工具权限。");
      data = { ...data, denied: policy.denied_tools };
    }
    // PawApp resolves the workspace from agent_id. The general chat APIs use the header.
    const res = await Q.host.fetch(
      "/timeslip/control?agent_id=" + encodeURIComponent(s.agentId),
      {
        method: "POST",
        signal,
        headers: {
          "Content-Type": "application/json",
          "X-Agent-Id": s.agentId,
          "X-TimeSlip-Action": "1",
          ...(s.chatId ? { "X-Chat-Id": s.chatId } : {}),
        },
        body: JSON.stringify({ chatId: s.chatId, op, ...data }),
      },
    );
    const x = await res.json().catch(() => null);
    if (!res.ok || !x || x.error)
      throw Error(x?.error || "TimeSlip 暂时不可用，刷新页面后重试。");
    return x;
  }
  function changeScope(s) {
    if (s.key === u.s?.key) return;
    if (u.s?.chatId && u.pending?.grant) stop(u.s, u.pending);
    else if (u.s?.chatId && u.access?.ticket)
      api(u.s, "revoke", { rev: u.state.rev, ticket: u.access.ticket }).catch(
        () => {},
      );
    if (s.chatId && u.s?.chatId && u.s.chatId !== s.chatId) {
      first = null;
      sent = "";
    }
    epoch++;
    if (!s.chatId) {
      if (!u.s || u.s.chatId || s.agentId !== u.s.agentId) {
        since = Date.now();
        sent = "";
        skip = false;
        first = auto() ? { agent: s.agentId, at: since } : null;
      }
    } else if (
      first &&
      (first.agent !== s.agentId ||
        Number(String(s.sessionId).split("-")[0]) < first.at)
    )
      first = null;

    u = {
      s,
      state: clean(),
      auto: auto(),
      ready: false,
      pending: inflight.get(s.key),
    };
    if (!s.chatId) u.state.on = !!first;
    set({});
  }
  async function monitor(force = false) {
    refreshLanguage();
    const s = scope();
    if (u.access?.expires <= Date.now() && !u.pending) {
      if (first) first.access = null;
      set({ access: null, device: false });
    }
    if (!s || !hosts || document.hidden) return;
    if (s.key !== u.s?.key) {
      changeScope(s);
      force = true;
    }
    const wrap = [...document.querySelectorAll("textarea.qwenpaw-sender-input")]
      .find((el) => el.getClientRects().length)
      ?.closest(".qwenpaw-chat-anywhere-chat");
    if (wrap !== u.wrap) set({ wrap });
    if (
      u.saving ||
      u.pending ||
      u.loading ||
      (!force &&
        Date.now() - last < (u.state.busy ? 1400 : u.ready ? 22000 : 4100))
    )
      return;
    if (!force && !s.chatId && u.ready) return;
    last = Date.now();
    const run = ++epoch;
    set({ loading: true });
    try {
      const x = await api(s, s.chatId ? "state" : "ready");
      if (!same(s) || run !== epoch) return;
      if (s.chatId && u.access?.rev && x.rev !== u.access.rev)
        set({ access: null, device: false });
      if (s.chatId && x.rev !== u.state.rev && u.open)
        set({ file: null, confirm: null });
      set({
        state: s.chatId ? x : u.state,
        ready: true,
        loading: false,
        offline: null,
      });
    } catch (e) {
      if (same(s) && run === epoch)
        set({ ready: false, loading: false, offline: e.message });
    }
  }
  function arm(value) {
    set({ access: null, device: false });
    skip = !value;
    first = value ? { agent: u.s.agentId, at: Date.now() } : null;
    set({ state: { ...u.state, on: value }, open: false, err: null });
  }
  function preference(on) {
    try {
      localStorage.setItem(pref, on ? "1" : "0");
      set({ auto: on });
      if (!u.s?.chatId) arm(on);
    } catch {
      set({ err: "浏览器拒绝保存偏好，请单独开启本次聊天。" });
    }
  }
  function draft(text, old = "") {
    const c = Q.chat.composer.read();
    if (!c || !u.s || !same(u.s)) return;
    if (!c.text || c.text === old) Q.chat.composer.replace(c, text);
  }
  const blocked = () => !!(u.pending || u.saving || u.state.busy || !u.ready);
  async function act(op, target = "", args = {}) {
    const { s, state: v } = u;
    if (blocked() || !same(s)) return;
    if (!s.chatId) {
      if (op === "enable" || op === "pause") arm(op === "enable");
      return;
    }
    const row = v.rows.find((r) => r.id === target);
    const carry =
      (op === "slip" || op === "fork") && row?.kind === "chat" ? row.q : "";
    const d = Q.chat.composer.read()?.text;
    if (
      d &&
      d !== u.refill &&
      ["switch", "adopt", "pause", "erase"].includes(op)
    ) {
      set({ err: "输入框还有草稿，请先复制或清空。" });
      return;
    }
    epoch++;
    set({ saving: true, loading: false, err: null });
    try {
      const x = await api(s, op, { target, rev: v.rev, ...args });
      if (!same(s)) return;
      const prev = u.refill;
      set({
        state: x,
        access: null,
        device: false,
        saving: false,
        open: op === "remove" || op === "import",
        file: null,
        confirm: null,
        refill: carry,
        notice: carry && d && d !== prev ? "原草稿已保留。" : "",
      });
      if (carry || prev) draft(carry, prev);
    } catch (e) {
      if (same(s)) {
        set({ saving: false, err: e.message, confirm: null });
        monitor(true);
      }
    }
  }
  function titleFor(tool) {
    return (
      {
        get_current_time: tr("查看时间"),
        Skill: tr("读取技能"),
        memory_search: tr("查询记忆"),
        remember: tr("更新记忆"),
        read_file: tr("读文件"),
        write_file: tr("写文件"),
        edit_file: tr("编辑文件"),
        append_file: tr("追加内容"),
        glob_search: tr("查找文件"),
        grep_search: tr("搜索文本"),
        browser: tr("离线浏览器"),
        computer: tr("页面操作"),
        execute_shell_command: tr("离线 Shell"),
        host_browser: tr("宿主浏览器"),
        desktop_screenshot: tr("屏幕截图"),
        web_search: tr("联网搜索"),
        web_fetch: tr("读取公开网页"),
      }[tool] || tr(tool).replace("__", " / ")
    );
  }
  async function toolsInfo() {
    const s = u.s;
    if (!s?.chatId) return;
    try {
      const capabilities = await api(s, "tools", { rev: u.state.rev });
      if (same(s)) set({ capabilities });
    } catch (e) {
      if (same(s)) set({ err: e.message });
    }
  }
  async function access(scope) {
    const s = u.s,
      v = u.state;
    if (!s || blocked() || !same(s)) return;
    const option = scope
      ? {
          scope,
          device: !!u.device,
          expires: Date.now() + (scope === "page" ? 28800000 : 600000),
        }
      : null;
    if (!s.chatId) {
      if (first) first.access = option;
      set({ access: option, device: !!option?.device });
      return;
    }
    set({ saving: true, err: null });
    try {
      if (!scope)
        await api(s, "revoke", { rev: v.rev, ticket: u.access?.ticket });
      const grant = scope
        ? await api(s, "grant", { rev: v.rev, scope, device: option.device })
        : null;
      if (same(s))
        set({
          access: grant ? { ...option, ...grant, rev: v.rev } : null,
          device: !!option?.device,
        });
    } catch (e) {
      if (same(s)) set({ err: e.message, access: null });
    } finally {
      if (same(s)) set({ saving: false });
    }
  }
  function toolsPane(view) {
    const x = view.capabilities,
      a = view.access;
    return h(
      "div",
      null,
      h(
        "div",
        { className: "tm-row tm-between" },
        h("strong", null, tr("随当前尝试使用")),
        h("small", null, tr("默认开启")),
      ),
      h(
        "p",
        null,
        tr(
          "专属文件和记忆可回档。技能只读。离线浏览器只打开本次尝试里的网页，Shell 只在本机 Docker 容器内执行。",
        ),
      ),
      x
        ? h(
            "div",
            { className: "tm-note tm-status" },
            h(
              "div",
              null,
              (x.browser ? tr("可检查网页") : tr("浏览器已停用")) +
                " · " +
                (x.shell ? tr("检测到 Docker") : tr("未检测到可用 Docker")) +
                " · " +
                (x.publicWeb ? tr("可读取公开网页") : tr("未开放网页读取")),
            ),
            h(
              "div",
              null,
              x.skills.length
                ? tr("可读技能 · ") + x.skills.join(lang === "en" ? ", " : "、")
                : tr("当前没有启用的文字技能"),
            ),
            h("small", null, tr("实际执行还需本机 Chromium 和相应容器镜像。")),
          )
        : h("small", null, tr("发送第一句后可查看当前环境。")),
      h("h3", null, tr("MCP 与联网搜索")),
      h(
        "p",
        null,
        tr(
          "沿用 QwenPaw 已启用的工具、白名单和审批。调用会把参数交给相应服务。联网请求、外部记录和操作不会随回档撤销。",
        ),
      ),
      a
        ? h(
            "div",
            null,
            h(
              "div",
              { className: "tm-row tm-between" },
              h(
                "strong",
                { className: "tm-ink" },
                a.scope === "page" ? tr("本页已授权") : tr("下一轮可用"),
              ),
              btn(tr("关闭扩展"), () => access(null), "tm-chip", blocked()),
            ),
            a.connected?.length
              ? h(
                  "details",
                  { className: "tm-note" },
                  h(
                    "summary",
                    null,
                    tr("上轮可用的扩展工具 · ") + a.connected.length,
                  ),
                  a.connected.map((t) => h("div", { key: t }, titleFor(t))),
                )
              : h(
                  "small",
                  null,
                  a.connected
                    ? tr(
                        "上轮没有可用的扩展工具。请在 QwenPaw 检查 MCP 或联网搜索是否开启。",
                      )
                    : tr("发送消息后，这里会列出当轮实际可用的扩展工具。"),
                ),
            h(
              "p",
              null,
              (a.device
                ? tr("包含宿主浏览器与屏幕截图。")
                : tr("未开放设备工具。")) +
                tr("最长至 ") +
                clock(a.expires) +
                tr("，回档或切换尝试即失效。"),
            ),
          )
        : h(
            "div",
            null,
            h(
              "label",
              { className: "tm-row" },
              h("input", {
                type: "checkbox",
                checked: !!view.device,
                disabled: blocked(),
                onChange: (e) => set({ device: e.target.checked }),
              }),
              tr("另允许宿主浏览器和屏幕截图"),
            ),
            view.device &&
              h(
                "p",
                { className: "tm-danger" },
                tr("可能读取真实浏览器或桌面中的私人内容，并交给所选模型。"),
              ),
            h(
              "div",
              { className: "tm-row tm-options" },
              btn(tr("本页使用"), () => access("page"), "tm-solid", blocked()),
              btn(tr("仅下一轮"), () => access("once"), "tm-chip", blocked()),
            ),
            h(
              "small",
              null,
              tr(
                "本页最长 8 小时，仅下一轮最长 10 分钟。刷新、回档或切换尝试后需重新选择。",
              ),
            ),
          ),
    );
  }
  async function decide(item, approved) {
    const { s, pending } = u;
    if (!pending || u.deciding || !same(s)) return;
    set({ deciding: true });
    try {
      await api(s, "decision", {
        id: item.id,
        approved,
        receipt: pending.receipt,
      });
      if (same(s) && u.pending === pending) set({ approval: null });
    } catch (e) {
      if (same(s)) set({ err: e.message });
    } finally {
      if (same(s)) set({ deciding: false });
    }
  }
  function review(view) {
    const a = view.approval;
    if (!a) return null;
    return h(
      "div",
      { className: "tm-approve", role: "alert" },
      h("b", null, tr("等待你确认 · ") + a.title),
      h("div", { className: "tm-note" }, a.source),
      a.details && h("div", { className: "tm-note" }, a.details),
      a.args && h("pre", null, a.args),
      h("p", null, tr("仅对当前请求生效。回档不能撤销已经执行的外部操作。")),
      h(
        "div",
        { className: "tm-row" },
        btn(tr("拒绝"), () => decide(a, false), "tm-chip", view.deciding),
        btn(tr("允许这一次"), () => decide(a, true), "tm-solid", view.deciding),
      ),
    );
  }
  async function release(s, pending, id) {
    if (
      !id ||
      id === s.chatId ||
      id !== pending.temporary ||
      !/^[a-f0-9-]{36}$/i.test(id)
    )
      throw Error("无法核对临时工具会话。");
    if (!pending.deletion)
      pending.deletion = (async () => {
        const r = await Q.host.fetch("/chats/" + encodeURIComponent(id), {
          method: "DELETE",
          headers: { "X-Agent-Id": s.agentId, "X-Chat-Id": id },
        });
        if (!r.ok || !(await r.json()).deleted)
          throw Error("临时会话清理失败。");
      })();
    await pending.deletion;
    await api(s, "released", { receipt: pending.receipt, id });
  }
  async function stop(s, pending) {
    if (!pending || pending.stopping) return;
    pending.stopping = true;
    try {
      await api(s, "cancel", { receipt: pending.receipt });
      for (let i = 0; pending.temporary && i < 45; i++) {
        const x = await api(s, "progress", { receipt: pending.receipt });
        if (x.idle) break;
        if (x.release) {
          await release(s, pending, x.release);
          break;
        }
        await new Promise((done) => setTimeout(done, 150));
      }
    } catch {}
    pending.ctl.abort();
  }
  async function watch(s, pending) {
    const { ctl, receipt } = pending;
    let failures = 0;
    const live = () =>
      !ctl.signal.aborted &&
      !pending.stopping &&
      inflight.get(s.key) === pending;
    while (live()) {
      await new Promise((done) => setTimeout(done, pending.grant ? 350 : 800));
      if (!live()) return;
      try {
        const x = await api(s, "progress", { receipt }, ctl.signal);
        if (!live() || x.idle) continue;
        if (x.release) {
          await release(s, pending, x.release);
          return;
        }
        if (x.connect) {
          const { id, provider_id, model } = x.connect;
          if (
            !same(s) ||
            !pending.grant ||
            !id ||
            id === s.chatId ||
            provider_id !== "timeslip-relay" ||
            model !== "timeslip-host-tools"
          )
            throw Error("无法确认临时工具会话。");
          const r = await Q.host.fetch(
            "/chats/" + encodeURIComponent(id) + "/model",
            {
              method: "PUT",
              signal: ctl.signal,
              headers: {
                "Content-Type": "application/json",
                "X-Agent-Id": s.agentId,
                "X-Chat-Id": id,
              },
              body: JSON.stringify({ provider_id, model }),
            },
          );
          const selected = await r.json();
          if (
            !r.ok ||
            selected.provider_id !== provider_id ||
            selected.model !== model
          )
            throw Error("未连接内部工具通道。");
          if (!live() || !same(s)) return;
          pending.temporary = id;
          await api(s, "connect", { receipt, ...x.connect }, ctl.signal);
        }
        if (live() && same(s))
          set({ progress: x.name, approval: x.approvals?.[0] || null });
        failures = 0;
      } catch (e) {
        if (!live()) return;
        if (++failures >= 3) {
          if (same(s)) set({ err: "与工具的连接中断，请核对操作。" });
          await stop(s, pending);
          return;
        }
      }
    }
  }
  async function preview(f) {
    const { s, state: v } = u;
    set({ previewing: true, err: null });
    try {
      const result = await api(s, "preview", { name: f.name, rev: v.rev });
      if (same(s) && u.file === f) set({ file: { ...f, jpeg: result.jpeg } });
    } catch (e) {
      if (same(s)) set({ err: e.message });
    } finally {
      if (same(s)) set({ previewing: false });
    }
  }
  async function submit(s, v, q, receipt, armFirst, model, grant, level) {
    const ctl = new AbortController();
    const pending = { q, ctl, receipt, grant };
    inflight.set(s.key, pending);
    epoch++;
    set({
      state: { ...v, on: true },
      loading: false,
      pending,
      err: null,
      open: false,
      notice: "",
      refill: null,
    });
    try {
      const initial = armFirst
        ? await api(s, "enable", { rev: "" }, ctl.signal)
        : v;
      if (same(s) && armFirst) set({ state: initial, ready: true });
      // The native selector can still be hydrating on a just-created chat.
      // Wait for this composer's choice, never substitute a different provider.
      let pick = await model;
      for (const ms of [80, 160, 320, 480, 700]) {
        if (pick?.model_id && pick.provider_id) break;
        await new Promise((resolve) => setTimeout(resolve, ms));
        if (ctl.signal.aborted || !same(s))
          throw Error("聊天已切换，请返回后重新发送。");
        pick = await Q.chat.composer.model().catch(() => null);
      }
      if (!pick?.model_id || !pick.provider_id)
        throw Error("请在输入框下方选择已配置的 QwenPaw 对话模型。");
      if (pick.provider_id === "timeslip-relay")
        throw Error("请在输入框下选择普通对话模型。");
      if (grant && !grant.ticket && armFirst) {
        grant = {
          ...grant,
          ...(await api(
            s,
            "grant",
            { rev: initial.rev, scope: grant.scope, device: grant.device },
            ctl.signal,
          )),
        };
      }
      if (grant && !grant.ticket) throw Error("请重新授权扩展工具。");
      if (ctl.signal.aborted || pending.stopping) throw Error("已停止。");
      watch(s, pending);
      const x = await api(
        s,
        "turn",
        {
          rev: initial.rev,
          q,
          receipt,
          model: pick,
          ticket: grant?.ticket,
          level,
        },
        ctl.signal,
      );
      if (same(s))
        set({
          state: x,
          ready: true,
          access:
            grant?.scope === "page"
              ? { ...grant, rev: x.rev, connected: x.extensions }
              : null,
          device: false,
        });
    } catch (e) {
      if (same(s)) {
        set({
          access: null,
          device: false,
          err:
            ctl.signal.aborted || pending.stopping
              ? "已停止，请核对最近回复和外部操作。"
              : e.message,
          ready: true,
        });
        setTimeout(() => {
          if (same(s)) draft(q);
        }, 180);
      }
    } finally {
      inflight.delete(s.key);
      if (u.s?.key === s.key) {
        set({ pending: null, approval: null, progress: null, deciding: false });
        monitor(true);
      }
    }
  }
  function packet(payload, request) {
    return {
      ...payload,
      input: [
        {
          role: "user",
          type: "message",
          content: [
            {
              type: "text",
              text:
                "/timeslip " +
                lang +
                " " +
                new Date(since).toLocaleString(lang, {
                  month: "2-digit",
                  day: "2-digit",
                  hour: "2-digit",
                  minute: "2-digit",
                  hourCycle: "h23",
                }),
              status: "created",
            },
          ],
          metadata: {
            qwenpaw_client_message_id:
              request.metadata?.qwenpaw_client_message_id,
          },
        },
      ],
    };
  }
  Q.chat.requestPayload.add(
    id,
    ({ payload, sessionId, selectedAgent }) => {
      const request = payload.input?.findLast((m) => m.role === "user");
      if (!request) return;
      const s = scope(),
        v = u.state;
      const fresh =
        !!s?.chatId &&
        (!u.s?.chatId || (u.s.chatId === s.chatId && !v.rev && !sent)) &&
        s.agentId === u.s?.agentId &&
        s.sessionId === sessionId &&
        Number(sessionId.split("-")[0]) >= since - 500;
      const start = !!(fresh && !skip && (first || auto()) && !sent);
      const accessChoice = start ? first?.access : u.access;
      first = null;
      if (!start && !v.on) {
        if (s?.chatId && !fresh && (!same(s) || !u.ready)) {
          set({ err: "正在核对会话，请稍等再发送。" });
          const pendingText = (request.content || [])
            .map((x) => x.text || "")
            .join("");
          setTimeout(() => {
            if (same(s)) draft(pendingText);
          }, 300);
          return packet(payload, request);
        }
        sent = sessionId;
        return;
      }
      const safe = packet(payload, request);
      const q = (request.content || []).map((x) => x.text || "").join("");
      if (
        !s?.chatId ||
        s.agentId !== selectedAgent ||
        s.sessionId !== sessionId ||
        (!fresh && !same(s)) ||
        (blocked() && !start)
      ) {
        set({ err: "本轮未发送，请等待当前操作完成，或刷新核对会话。" });
        setTimeout(() => draft(q), 250);
        return safe;
      }
      if (request.content.some((x) => x.type !== "text") || !q.trim()) {
        set({ err: "请从回档面板的「文件」导入文本。原生附件未发送。" });
        setTimeout(() => draft(q), 250);
        return safe;
      }
      const pick = Q.chat.composer.model().catch(() => null);
      if (fresh) changeScope(s);
      sent = sessionId;
      submit(
        s,
        v,
        q,
        request.metadata?.qwenpaw_client_message_id || crypto.randomUUID(),
        start,
        pick,
        accessChoice,
        payload.request_context?.approval_level,
      );
      return safe;
    },
    { id: "timeslip.protect", order: 100 },
  );
  function close() {
    set({ open: false, confirm: null, file: null });
  }
  function open(tab = "回档") {
    set({ open: true, tab, confirm: null, file: null, err: null });
    monitor(true);
  }
  function ask(text, op, target) {
    set({ open: true, confirm: { text, op, target } });
  }
  function copy(text) {
    navigator.clipboard.writeText(text).then(
      () => set({ notice: "已复制" }),
      () => set({ err: "请选中文字复制。" }),
    );
  }
  async function file(name) {
    const { s, state: v } = u;
    try {
      const result = await api(s, "read", { name, rev: v.rev });
      if (same(s) && u.state.rev === v.rev)
        set({ open: true, file: result, tab: "文件" });
    } catch (e) {
      if (same(s)) set({ err: e.message });
    }
  }
  async function importText(ev) {
    const f = ev.target.files?.[0],
      s = u.s,
      rev = u.state.rev;
    ev.target.value = "";
    if (!f) return;
    try {
      if (f.size > 1048576) throw Error("请使用 1 MiB 以内的 UTF-8 文本文件。");
      const content = new TextDecoder("utf-8", { fatal: true }).decode(
        await f.arrayBuffer(),
      );
      if (same(s) && u.state.rev === rev)
        await act("import", "", { name: f.name, content });
    } catch (e) {
      set({ err: "导入失败，请选择 1 MiB 内的 UTF-8 文本。" });
    }
  }
  function save(name, body) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([body], { type: "text/plain;charset=utf-8" }),
    );
    a.download = name.split("/").pop();
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }
  function lines(text) {
    return text
      .split(/(```[\s\S]*?```)/g)
      .map((chunk, i) =>
        i % 2
          ? h(
              "pre",
              { key: i },
              chunk.slice(3, -3).replace(/^[a-z0-9_-]*\n/i, ""),
            )
          : h(
              R.Fragment,
              { key: i },
              ...chunk
                .split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/g)
                .map((s, j) =>
                  j % 2
                    ? h(
                        s.startsWith("*") ? "strong" : "code",
                        { key: j },
                        s.slice(
                          s.startsWith("*") ? 2 : 1,
                          s.startsWith("*") ? -2 : -1,
                        ),
                      )
                    : s,
                ),
            ),
      );
  }
  function bubble(role, text) {
    return h(
      "div",
      { className: role === "user" ? "tm-mine" : "tm-them" },
      role === "assistant" &&
        h(
          "div",
          { className: "tm-by" },
          h("span", { className: "tm-icon" }, "Q"),
          "QwenPaw",
        ),
      h(
        "div",
        { className: "tm-text" },
        role === "assistant" ? lines(text) : text,
      ),
    );
  }
  function log(view, palette) {
    const v = view.state;
    return h(
      "div",
      {
        className: "tm-log tm",
        style: palette,
        "aria-label": tr("TimeSlip 当前对话"),
      },
      h(
        "div",
        { className: "tm-body" },
        v.base.map((m, i) => h("div", { key: i }, bubble(m.role, m.content))),
        v.base.length > 0 &&
          h(
            "div",
            { className: "tm-boundary" },
            tr("从这里开始保护 · 之前的聊天仅保留文字"),
          ),
        !v.rows.length &&
          !view.pending &&
          h(
            "div",
            { className: "tm-start" },
            h(
              "b",
              null,
              v.undo ? tr("已回到发送前") : tr("从这里开始，随时重说"),
            ),
            h(
              "p",
              null,
              v.undo
                ? tr("修改下方原话，或点右上角撤销。")
                : tr(
                    "像平常一样发送消息。对话、专属记忆和文本文件会一起保存。",
                  ),
            ),
          ),
        v.rows.map((r) =>
          h(
            "article",
            { key: r.id, id: "tm-" + r.id },
            bubble("user", promptLabel(r)),
            h(
              "div",
              { className: "tm-actions" },
              h("span", null, clock(r.time)),
              btn(
                tr("↶ 从这句重说"),
                () => act("slip", r.id),
                "tm-back",
                blocked(),
              ),
              btn(tr("另试一次"), () => act("fork", r.id), "", blocked()),
            ),
            r.actions?.length > 0 &&
              h(
                "details",
                { className: "tm-trace" },
                h(
                  "summary",
                  null,
                  (lang === "en"
                    ? r.actions.length +
                      (r.actions.length === 1 ? " tool call" : " tool calls")
                    : "使用工具 " + r.actions.length + " 次") +
                    (r.actions.some((a) => !a.ok) ? tr(" · 含未完成操作") : ""),
                ),
                ...r.actions.map((a, i) =>
                  h(
                    "div",
                    { key: i },
                    (a.ok ? "✓ " : "× ") +
                      titleFor(a.name) +
                      (a.external ? tr(" · 外部") : ""),
                  ),
                ),
              ),
            r.a && bubble("assistant", r.a),
            r.changes.length > 0 &&
              h(
                "div",
                { className: "tm-row" },
                r.changes.map((k) =>
                  v.files.includes(k)
                    ? btn("▤ " + k, () => file(k), "tm-chip", false, {
                        key: k,
                        title: tr("打开当前版本"),
                      })
                    : h("span", { key: k }, tr("已移除 · ") + k),
                ),
              ),
            r.a &&
              h(
                "div",
                { className: "tm-actions tm-left" },
                btn(tr("复制"), () => copy(r.a)),
                h("span", null, r.model),
              ),
          ),
        ),
        view.pending &&
          h(
            "div",
            null,
            bubble("user", view.pending.q),
            h(
              "div",
              { className: "tm-row tm-pending" },
              h("b", null, titleFor(view.progress || "正在回复") + "…"),
              btn(tr("停止"), () => stop(view.s, view.pending)),
            ),
            review(view),
          ),
        view.err &&
          h("div", { className: "tm-err", role: "alert" }, tr(view.err)),
        view.notice && h("div", { className: "tm-note" }, tr(view.notice)),
      ),
    );
  }
  function jump(r) {
    close();
    const x = document.getElementById("tm-" + r.id);
    if (x) {
      x.scrollIntoView({ block: "center", behavior: "smooth" });
      x.animate([{ opacity: 0.4 }, { opacity: 1 }], 600);
    }
  }
  function historyList(v) {
    return h(
      R.Fragment,
      null,
      h(
        "div",
        { className: "tm-row tm-between" },
        h("strong", null, tr("想从哪一句重说？")),
        h("small", null, tr("点原话定位")),
      ),
      !v.rows.length &&
        h("p", null, tr("发出第一句话后，回档点会自动出现在这里。")),
      v.rows
        .slice()
        .reverse()
        .map((r) =>
          h(
            "div",
            { className: "tm-item", key: r.id },
            btn(
              h(
                R.Fragment,
                null,
                h("div", { className: "tm-ell" }, promptLabel(r)),
                h("small", null, moment(r.time)),
              ),
              () => jump(r),
              "tm-grow",
            ),
            btn(tr("↶ 回档"), () => act("slip", r.id), "tm-ink", blocked()),
          ),
        ),
      v.rows.length > 0 &&
        h("p", null, tr("回到这句发送之前，旧结果保留在「尝试」。")),
    );
  }
  function attempts(v) {
    return h(
      R.Fragment,
      null,
      btn(
        tr("＋ 从现在另试一次"),
        () => act("fork", "tip"),
        "tm-chip",
        blocked(),
      ),
      v.branches.map((b) =>
        h(
          "div",
          { key: b.id, className: "tm-item" },
          btn(
            h(
              R.Fragment,
              null,
              h(
                "b",
                null,
                branchLabel(b.name) + (b.id === v.current ? tr(" · 当前") : ""),
              ),
              h(
                "div",
                { className: "tm-ell" },
                promptLabel({ kind: b.kind, q: b.summary }) || tr("尚未发送"),
              ),
              h("small", null, moment(b.time)),
            ),
            () => act("switch", b.id),
            "tm-grow",
            blocked() || b.id === v.current,
          ),
          b.id === v.current
            ? b.id !== "main" &&
                btn(
                  tr("采用"),
                  () =>
                    ask(
                      "将这次尝试作为主线，原主线仍可从尝试列表找回。",
                      "adopt",
                    ),
                  "tm-chip",
                  blocked(),
                )
            : h(
                "div",
                null,
                btn(tr("打开"), () => act("switch", b.id), "tm-ink", blocked()),
                b.id !== "main" &&
                  btn(
                    tr("删除"),
                    () =>
                      ask(
                        "删除这条尝试及其独有内容？此操作无法撤销。",
                        "remove",
                        b.id,
                      ),
                    "",
                    blocked(),
                  ),
              ),
        ),
      ),
    );
  }
  function filesPanel(v) {
    return h(
      R.Fragment,
      null,
      h(
        "div",
        { className: "tm-row tm-between" },
        h("b", null, tr("当前文件 · ") + v.files.length),
        h(
          "label",
          { className: "tm-btn tm-chip" },
          u.s?.chatId ? tr("导入文本") : tr("发送首句后可导入"),
          h("input", {
            type: "file",
            disabled: !u.s?.chatId,
            hidden: true,
            onChange: importText,
          }),
        ),
      ),
      ...v.files.map((k) =>
        btn("▤ " + k, () => file(k), "tm-item", false, { key: k }),
      ),
      h(
        "p",
        null,
        tr("打开文件即可下载。导入同名文件会在当前尝试中创建新版本。"),
      ),
      h("b", null, tr("专属记忆 · ") + Object.keys(v.memory).length),
      ...Object.entries(v.memory).map(([k, t]) =>
        h(
          "div",
          { className: "tm-item", key: k },
          h("b", null, k),
          h("span", null, t),
        ),
      ),
      h("p", null, tr("只在当前尝试中使用，不会自动写入共享工作区。")),
    );
  }
  function panel(view, colors) {
    const v = view.state,
      asker = view.confirm,
      f = view.file;
    const tabs = ["回档", "尝试", "文件", "工具", "设置"];
    return h(
      "dialog",
      {
        className: "tm-panel tm",
        style: colors,
        ref: (d) => {
          if (d && !d.open) d.showModal();
        },
        onCancel: close,
        onClick: (e) => {
          if (e.target === e.currentTarget) close();
        },
      },
      h(
        "div",
        { className: "tm-inner" },
        h(
          "div",
          { className: "tm-row tm-between" },
          h(
            "strong",
            null,
            "TimeSlip",
            h(
              "span",
              { className: "tm-thin" },
              "   /   " + (f ? f.name : v.on ? active(v) : tr("回档")),
            ),
          ),
          btn("×", close, "tm-x", false, { "aria-label": tr("关闭") }),
        ),
        view.err &&
          h("div", { className: "tm-err", role: "alert" }, tr(view.err)),
        view.offline &&
          h(
            "div",
            { className: "tm-err" },
            tr(view.offline),
            btn(tr("重试"), () => monitor(true)),
          ),
        asker
          ? h(
              "div",
              null,
              h("p", null, tr(asker.text)),
              btn(tr("取消"), () => set({ confirm: null })),
              btn(
                tr("确认"),
                () => act(asker.op, asker.target, { confirm: u.s.chatId }),
                "tm-solid",
                blocked(),
              ),
            )
          : f
            ? h(
                "div",
                null,
                /\.html?$/i.test(f.name) &&
                  btn(
                    view.previewing ? tr("正在生成…") : tr("离线预览"),
                    () => preview(f),
                    "tm-chip",
                    view.previewing,
                  ),
                f.jpeg &&
                  h("img", {
                    className: "tm-preview",
                    src: "data:image/jpeg;base64," + f.jpeg,
                    alt: tr("当前版本的网页快照"),
                  }),
                h("pre", null, f.content),
                btn(tr("返回"), () => set({ file: null })),
                btn(tr("下载文件"), () => save(f.name, f.content), "tm-solid"),
              )
            : h(
                R.Fragment,
                null,
                v.on &&
                  h(
                    "div",
                    { className: "tm-tabs" },
                    tabs.map((t) =>
                      btn(
                        tr(t),
                        () => {
                          set({ tab: t });
                          if (t === "工具") toolsInfo();
                        },
                        view.tab === t ? "tm-chip" : "",
                        false,
                        { key: t },
                      ),
                    ),
                  ),
                v.on && view.tab !== "设置"
                  ? view.tab === "回档"
                    ? historyList(v)
                    : view.tab === "尝试"
                      ? attempts(v)
                      : view.tab === "工具"
                        ? toolsPane(view)
                        : filesPanel(v)
                  : h(
                      "div",
                      null,
                      !v.on &&
                        h(
                          "div",
                          null,
                          h(
                            "h3",
                            null,
                            v.rev
                              ? tr("继续上次的探索")
                              : tr("想换个说法，随时回来"),
                          ),
                          h(
                            "p",
                            null,
                            v.rev
                              ? tr(
                                  "恢复上次的专属对话，暂停期间的新消息不会加入。",
                                )
                              : tr(
                                  "开启后照常聊天。回档会一起恢复对话、专属记忆和文本文件。旧尝试随时能找回来。",
                                ),
                          ),
                          btn(
                            v.rev ? tr("继续保护") : tr("开启回档"),
                            () => act("enable"),
                            "tm-solid",
                            blocked(),
                          ),
                        ),
                      h(
                        "p",
                        null,
                        tr(
                          "沿用下方模型，使用专属记忆和隔离文件。已启用的技能、离线浏览器和容器可按环境使用。MCP 等外部工具可在「工具」中按页授权。",
                        ) +
                          (!v.rev && view.s?.chatId
                            ? tr(
                                "首次开启会带入最近最多 100 条普通消息的文字。",
                              )
                            : ""),
                      ),
                      languagePicker(),
                      h(
                        "div",
                        { className: "tm-row tm-between" },
                        h("strong", null, tr("新聊天")),
                        btn(
                          tr("手动开启"),
                          () => preference(false),
                          !view.auto ? "tm-chip" : "",
                        ),
                        btn(
                          tr("默认开启"),
                          () => preference(true),
                          view.auto ? "tm-chip" : "",
                        ),
                      ),
                      h(
                        "p",
                        null,
                        tr(
                          "偏好保存在当前浏览器。未主动删除的存档会跨重启保留。",
                        ),
                      ),
                      v.on &&
                        v.rev &&
                        btn(
                          tr("导出当前对话"),
                          () =>
                            save(
                              "TimeSlip.txt",
                              [
                                "TimeSlip · " + active(v),
                                ...v.base.map((m) => m.role + "\n" + m.content),
                                ...v.rows.map(
                                  (r) =>
                                    moment(r.time) +
                                    "\n" +
                                    promptLabel(r) +
                                    (r.a ? "\n\nQwenPaw\n" + r.a : ""),
                                ),
                                tr("专属记忆") +
                                  "\n" +
                                  JSON.stringify(v.memory, null, 2),
                              ].join("\n\n"),
                            ),
                          "tm-chip",
                        ),
                      v.on &&
                        btn(
                          view.s?.chatId ? tr("暂停保护") : tr("仅本次关闭"),
                          () => act("pause"),
                          "",
                          blocked(),
                        ),
                      v.rev &&
                        btn(
                          tr("清除此聊天的存档"),
                          () =>
                            ask(
                              "全部尝试、专属记忆与文件将被清除，无法撤销。请先下载需要的文件。",
                              "erase",
                            ),
                          "tm-danger",
                          blocked(),
                        ),
                    ),
              ),
      ),
    );
  }
  const active = (v) =>
    branchLabel(v.branches.find((b) => b.id === v.current)?.name);
  const css = `
.tm{font:14px/1.65 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;color:var(--ink);white-space:normal;overflow-wrap:anywhere;letter-spacing:.01em}
.tm .tm-btn{border:0;cursor:pointer;background:transparent;padding:6px 9px;border-radius:9px;text-align:left;color:inherit;font:inherit;line-height:1.4;white-space:nowrap}
.tm .tm-btn:hover{background:var(--soft);color:var(--accent)}
.tm .tm-btn:disabled{cursor:default;opacity:.68}
.tm .tm-chip,.tm .tm-trigger.on{background:var(--soft);color:var(--accent);font-weight:550}
.tm .tm-solid,.tm .tm-solid:hover{background:var(--accent);color:var(--bg);font-weight:600;padding:9px 17px}
.tm-row,.tm-actions,.tm-item,.tm-tabs,.tm-head{display:flex;align-items:center;gap:7px}
.tm-row{flex-wrap:wrap}
.tm-between{justify-content:space-between}
.tm-head{display:inline-flex;gap:2px;position:relative}
.tm-head .tm-trigger{font-size:14px;min-height:34px;max-width:35vw;overflow:hidden;text-overflow:ellipsis}
.tm .tm-ink,.tm-pending{color:var(--accent)}
.tm-panel{position:fixed;inset:65px 28px auto auto;width:min(440px,calc(100vw - 32px));max-height:calc(100dvh - 98px);margin:0;border:1px solid var(--line);background:var(--bg);border-radius:20px;box-shadow:0 18px 64px #0002;padding:0;z-index:10000}
.tm-panel::backdrop{background:#11121722}
.tm-inner{padding:18px 22px 22px}
.tm-inner>div:first-child{font-size:17px;margin-bottom:10px}
.tm .tm-x{font-size:21px;line-height:1}
.tm-inner .tm-tabs{border-bottom:1px solid var(--line);padding:0 0 13px;margin-bottom:17px}
.tm-tabs .tm-btn{text-align:center;flex:1;padding-inline:3px}
.tm-status,.tm-approve{border-radius:12px;padding:12px 14px;background:var(--bubble);margin:9px 0 16px}
.tm-options{margin:16px 0 8px}
.tm-preview{width:100%;margin-top:12px;border-radius:8px}
.tm-trace{font-size:13px;color:var(--dim);margin-top:12px}
.tm-trace summary{cursor:pointer}
.tm-approve pre{max-height:180px;background:var(--bg)}
.tm-panel{overflow-y:auto}

.tm-inner .tm-item{padding:8px 0;border-bottom:1px solid var(--line);width:100%;gap:6px;border-radius:0;white-space:normal}
.tm .tm-grow{min-width:0;flex:1;padding:6px}
.tm .tm-ell{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tm p,.tm small,.tm-note,.tm-thin{font-size:13px;color:var(--dim);font-weight:400;line-height:1.75}
.tm p{margin:12px 0}
.tm small{font-size:12px}
.tm .tm-danger,.tm .tm-err{color:var(--danger)}
.tm-err{padding:9px;background:var(--bubble);border-radius:9px}
.tm-log{order:-1;min-height:0;flex:1 1 0%;overflow:auto;overscroll-behavior:contain;width:100%;font-size:16px}
.qwenpaw-chat-anywhere-chat:has(>.tm-log)>.qwenpaw-chat-anywhere-message-list{display:none!important}
.tm-body{max-width:920px;padding:68px 34px 28px;margin:0 auto}
.tm-mine{margin:18px 0 5px;display:flex;justify-content:end}
.tm-text{white-space:pre-wrap;line-height:1.85}
.tm-mine .tm-text{background:var(--bubble);max-width:86%;padding:10px 17px;border-radius:17px 17px 4px 17px}
.tm-actions{font-size:12px;color:var(--dim);justify-content:end;flex-wrap:wrap;gap:4px}
.tm-actions .tm-btn{padding:5px 7px}
.tm .tm-back{color:var(--accent)}
.tm-actions.tm-left{justify-content:start;margin:5px 0 14px}
.tm .tm-by{margin:16px 0 7px;display:flex;gap:9px;align-items:center;font-size:14px;font-weight:550}
.tm-icon{display:grid;place-items:center;border-radius:50%;width:27px;height:27px;background:var(--soft);color:var(--accent);font:bold 17px system-ui}
.tm-start{text-align:center;margin:8vh auto 15px;max-width:390px}
.tm-start b{font-size:24px;font-weight:550}
.tm-log article{padding-bottom:5px}
.tm .tm-boundary{font-size:12px;text-align:center;margin:20px 0;color:var(--dim)}
.tm code,.tm pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--bubble);border-radius:8px;font:14px/1.65 ui-monospace,monospace;padding:3px 5px}
.tm pre{max-height:45vh;overflow:auto;padding:15px}
.tm .tm-pending{padding:16px 0;font-size:14px}
@media(max-width:720px){.tm-panel{inset:58px 12px auto auto}.tm-body{padding:68px 14px 18px}.tm-head .tm-extra{display:none}.tm-inner{padding:14px}.tm-log{font-size:15px}}
`;
  function Header() {
    const view = R.useSyncExternalStore(subscribe, () => u),
      dark = Q.host.useTheme() === "dark";
    const colors = dark
      ? {
          "--ink": "#eeeae7",
          "--dim": "#b2b3b6",
          "--accent": "#82e0c9",
          "--soft": "#26413c",
          "--bg": "#202427",
          "--line": "#ffffff23",
          "--bubble": "#343638",
          "--danger": "#ffac9c",
        }
      : {
          "--ink": "#302f2c",
          "--dim": "#74706a",
          "--accent": "#087868",
          "--soft": "#e1f5ef",
          "--bg": "#fff",
          "--line": "#24272a1a",
          "--bubble": "#f6f4f0",
          "--danger": "#af3123",
        };
    R.useEffect(() => {
      hosts++;
      const timer = setInterval(() => monitor(), 350);
      const focus = () => monitor(true);
      window.addEventListener("focus", focus);
      document.addEventListener("visibilitychange", focus);
      monitor(true);
      return () => {
        hosts--;
        clearInterval(timer);
        window.removeEventListener("focus", focus);
        document.removeEventListener("visibilitychange", focus);
      };
    }, []);
    R.useLayoutEffect(() => {
      const e = view.wrap?.querySelector(".tm-log");
      if (e) e.scrollTop = e.scrollHeight;
    }, [
      view.state.rev,
      view.s?.key,
      view.wrap,
      view.pending,
      view.err,
      view.approval?.id,
    ]);
    const v = view.state,
      name = active(v),
      time = v.rows.at(-1)?.time;
    const title = view.offline
      ? tr("未连接")
      : v.on
        ? "↶ " + name + (time ? " · " + clock(time).slice(0, 5) : "")
        : tr("↶ 开启回档");
    return h(
      R.Fragment,
      null,
      h("style", null, css),
      h(
        "div",
        { className: "tm tm-head", style: colors },
        v.undo && btn(tr("撤销回档"), () => act("undo"), "tm-extra", blocked()),
        v.on &&
          v.current !== "main" &&
          btn(tr("← 主线"), () => act("switch", "main"), "tm-extra", blocked()),
        v.on &&
          v.current !== "main" &&
          btn(
            tr("采用"),
            () => ask("采用后，原主线保留在尝试里。", "adopt"),
            "tm-extra tm-ink",
            blocked(),
          ),
        btn(
          title + (view.access ? tr(" · 扩展") : "") + " ⌄",
          () => open(),
          "tm-trigger" + (v.on ? " on" : ""),
          false,
          { title: tr("TimeSlip · 回档与尝试"), "aria-label": "TimeSlip" },
        ),
        view.open && panel(view, colors),
      ),
      view.wrap?.isConnected &&
        v.on &&
        view.s?.chatId &&
        portal(log(view, colors), view.wrap),
    );
  }
  const english = {
    语言: "Language",
    "跟随 QwenPaw": "Follow QwenPaw",
    "浏览器无法保存语言偏好，本页仍可使用。":
      "Your browser couldn't save this language. It applies to this page only.",
    回档: "Rewind",
    尝试: "Attempts",
    文件: "Files",
    工具: "Tools",
    设置: "Settings",
    主线: "Main",
    分支: "Attempt",
    回档前: "Before rewind",
    原主线: "Previous main",
    "导入 ": "Imported ",
    刚刚: "Just now",
    "无法确认当前工具权限，请检查 QwenPaw 安全设置。":
      "Couldn't verify tool permissions. Check your QwenPaw security settings.",
    "无法确认当前工具权限。": "Couldn't verify tool permissions.",
    "TimeSlip 暂时不可用，刷新页面后重试。":
      "TimeSlip is unavailable. Refresh the page and try again.",
    "浏览器拒绝保存偏好，请单独开启本次聊天。":
      "Your browser couldn't save this preference. Turn on TimeSlip for this chat.",
    "输入框还有草稿，请先复制或清空。":
      "Copy or clear the draft in the composer first.",
    "原草稿已保留。": "Your draft is still in the composer.",
    查看时间: "Check time",
    读取技能: "Read skill",
    查询记忆: "Search memory",
    更新记忆: "Update memory",
    读文件: "Read file",
    写文件: "Write file",
    编辑文件: "Edit file",
    追加内容: "Append text",
    查找文件: "Find files",
    搜索文本: "Search text",
    离线浏览器: "Offline browser",
    页面操作: "Page interaction",
    "离线 Shell": "Offline shell",
    宿主浏览器: "Host browser",
    屏幕截图: "Screenshot",
    联网搜索: "Web search",
    读取公开网页: "Fetch public page",
    随当前尝试使用: "Tools for this attempt",
    默认开启: "On by default",
    "专属文件和记忆可回档。技能只读。离线浏览器只打开本次尝试里的网页，Shell 只在本机 Docker 容器内执行。":
      "Rewind restores this attempt's files and memory. Skills are read-only. The offline browser opens only pages from this attempt. Shell commands run in a local Docker container.",
    可检查网页: "Page inspection available",
    浏览器已停用: "Browser disabled",
    "检测到 Docker": "Docker detected",
    "未检测到可用 Docker": "Docker unavailable",
    可读取公开网页: "Public web access enabled",
    未开放网页读取: "Web access disabled",
    "可读技能 · ": "Readable skills · ",
    当前没有启用的文字技能: "No text skills enabled",
    "实际执行还需本机 Chromium 和相应容器镜像。":
      "These tools require local Chromium and the appropriate container images.",
    "发送第一句后可查看当前环境。":
      "Send a message to check which tools are available.",
    "MCP 与联网搜索": "MCP and web search",
    "沿用 QwenPaw 已启用的工具、白名单和审批。调用会把参数交给相应服务。联网请求、外部记录和操作不会随回档撤销。":
      "QwenPaw's enabled tools, allowlist and approvals still apply. Tools send their arguments to external services. Rewinding cannot undo network requests, external records or actions.",
    本页已授权: "Allowed on this page",
    下一轮可用: "Allowed for the next turn",
    关闭扩展: "Turn off access",
    "上轮可用的扩展工具 · ": "External tools last turn · ",
    "上轮没有可用的扩展工具。请在 QwenPaw 检查 MCP 或联网搜索是否开启。":
      "No external tools were available last turn. Check whether MCP or web search is enabled in QwenPaw.",
    "发送消息后，这里会列出当轮实际可用的扩展工具。":
      "After you send a message, the external tools available that turn will appear here.",
    "包含宿主浏览器与屏幕截图。": "Includes the host browser and screenshots. ",
    "未开放设备工具。": "Device tools are off. ",
    "最长至 ": "Access ends at ",
    "，回档或切换尝试即失效。":
      " or when you rewind or switch attempts, whichever comes first.",
    另允许宿主浏览器和屏幕截图: "Also allow the host browser and screenshots",
    "可能读取真实浏览器或桌面中的私人内容，并交给所选模型。":
      "This may share private content from your browser or desktop with the selected model.",
    本页使用: "Allow on this page",
    仅下一轮: "Next turn only",
    "本页最长 8 小时，仅下一轮最长 10 分钟。刷新、回档或切换尝试后需重新选择。":
      "Page access lasts up to 8 hours. Next-turn access lasts up to 10 minutes. Refreshing, rewinding or switching attempts ends access.",
    "等待你确认 · ": "Approval needed · ",
    "仅对当前请求生效。回档不能撤销已经执行的外部操作。":
      "This decision applies to this request only. Rewinding cannot undo external actions.",
    拒绝: "Deny",
    允许这一次: "Allow once",
    "无法核对临时工具会话。": "Couldn't verify the temporary tool session.",
    "临时会话清理失败。": "Couldn't clear the temporary session.",
    "无法确认临时工具会话。": "Couldn't confirm the temporary tool session.",
    "未连接内部工具通道。": "The internal tool connection is unavailable.",
    "与工具的连接中断，请核对操作。":
      "Tool connection interrupted. Check which actions completed.",
    "聊天已切换，请返回后重新发送。":
      "This chat changed. Go back and resend your message.",
    "请在输入框下方选择已配置的 QwenPaw 对话模型。":
      "Select a configured QwenPaw chat model below the composer.",
    "请在输入框下选择普通对话模型。":
      "Select a regular chat model below the composer.",
    "请重新授权扩展工具。": "Grant access to external tools again.",
    "已停止。": "Stopped.",
    "已停止，请核对最近回复和外部操作。":
      "Stopped. Check the last reply and any external actions.",
    "正在核对会话，请稍等再发送。":
      "Checking the session. Wait a moment before sending.",
    "本轮未发送，请等待当前操作完成，或刷新核对会话。":
      "Message not sent. Wait for the current action to finish or refresh to check the session.",
    "请从回档面板的「文件」导入文本。原生附件未发送。":
      "Import text under Files in the TimeSlip panel. Attachments were not sent.",
    已复制: "Copied",
    "请选中文字复制。": "Select the text and copy it.",
    "请使用 1 MiB 以内的 UTF-8 文本文件。":
      "Choose a UTF-8 text file up to 1 MiB.",
    "导入失败，请选择 1 MiB 内的 UTF-8 文本。":
      "Import failed. Choose a UTF-8 text file up to 1 MiB.",
    "TimeSlip 当前对话": "Current TimeSlip chat",
    "从这里开始保护 · 之前的聊天仅保留文字":
      "Protection starts here · Only text from earlier messages is included",
    已回到发送前: "Back to before you sent it",
    "从这里开始，随时重说": "You can rewind from here",
    "修改下方原话，或点右上角撤销。":
      "Edit your original message below or undo the rewind at the top right.",
    "像平常一样发送消息。对话、专属记忆和文本文件会一起保存。":
      "Chat as usual. TimeSlip saves the conversation, private memory and text files together.",
    "↶ 从这句重说": "↶ Edit and retry",
    另试一次: "Try another way",
    " · 含未完成操作": " · Some actions didn't finish",
    " · 外部": " · External",
    打开当前版本: "Open current version",
    "已移除 · ": "Removed · ",
    复制: "Copy",
    正在回复: "Replying",
    停止: "Stop",
    "想从哪一句重说？": "Which message would you change?",
    点原话定位: "Click to jump",
    "发出第一句话后，回档点会自动出现在这里。":
      "Send your first message to see rewind points here.",
    "↶ 回档": "↶ Rewind",
    "回到这句发送之前，旧结果保留在「尝试」。":
      "Go back to just before you sent the message. The previous result stays in Attempts.",
    "＋ 从现在另试一次": "＋ Start another attempt here",
    " · 当前": " · Current",
    尚未发送: "No messages yet",
    采用: "Make main",
    "将这次尝试作为主线，原主线仍可从尝试列表找回。":
      "Make this your main attempt? You can still open the previous one in Attempts.",
    打开: "Open",
    删除: "Delete",
    "删除这条尝试及其独有内容？此操作无法撤销。":
      "Delete this attempt and its unique content? This cannot be undone.",
    "当前文件 · ": "Current files · ",
    导入文本: "Import text",
    发送首句后可导入: "Send a message to import",
    "打开文件即可下载。导入同名文件会在当前尝试中创建新版本。":
      "Open a file to download it. Importing the same name creates a new version in this attempt.",
    "专属记忆 · ": "Private memory · ",
    "只在当前尝试中使用，不会自动写入共享工作区。":
      "Only used in this attempt. Nothing is automatically saved to the shared workspace.",
    关闭: "Close",
    重试: "Retry",
    取消: "Cancel",
    确认: "Confirm",
    "正在生成…": "Generating…",
    离线预览: "Offline preview",
    当前版本的网页快照: "Snapshot of the current page",
    返回: "Back",
    下载文件: "Download file",
    继续上次的探索: "Resume your last attempt",
    "想换个说法，随时回来": "Come back and try a different prompt",
    "恢复上次的专属对话，暂停期间的新消息不会加入。":
      "Resume your protected chat. Messages sent while paused won't be included.",
    "开启后照常聊天。回档会一起恢复对话、专属记忆和文本文件。旧尝试随时能找回来。":
      "Chat as usual. Rewind restores the conversation, private memory and text files together. You can reopen earlier attempts anytime.",
    继续保护: "Resume protection",
    开启回档: "Enable rewind",
    "沿用下方模型，使用专属记忆和隔离文件。已启用的技能、离线浏览器和容器可按环境使用。MCP 等外部工具可在「工具」中按页授权。":
      "Uses your selected model with private memory and isolated files. Skills, offline browsing and containers depend on your setup. Allow MCP and other external tools for this page under Tools. ",
    "首次开启会带入最近最多 100 条普通消息的文字。":
      "When first enabled, TimeSlip includes text from up to 100 recent chat messages.",
    新聊天: "New chats",
    手动开启: "Enable manually",
    "偏好保存在当前浏览器。未主动删除的存档会跨重启保留。":
      "Preferences are saved in this browser. Saved attempts survive restarts until you delete them.",
    导出当前对话: "Export chat",
    专属记忆: "Private memory",
    暂停保护: "Pause protection",
    仅本次关闭: "Off for this chat",
    清除此聊天的存档: "Delete this chat's archive",
    "全部尝试、专属记忆与文件将被清除，无法撤销。请先下载需要的文件。":
      "Permanently delete all attempts, private memory and files? Download anything you need first. This cannot be undone.",
    未连接: "Disconnected",
    "↶ 开启回档": "↶ Enable rewind",
    撤销回档: "Undo rewind",
    "← 主线": "← Main",
    "采用后，原主线保留在尝试里。":
      "Make this your main attempt? The previous main stays in Attempts.",
    " · 扩展": " · External tools",
    "TimeSlip · 回档与尝试": "TimeSlip · Rewind and attempts",
    "存档链异常，已停止。":
      "Stopped because the saved history is inconsistent.",
    "请使用普通的相对文件名。": "Use a simple relative file name.",
    "请使用 1 MiB 以内的文本文件。": "Use a text file up to 1 MiB.",
    "文件与目录重名。": "A file and a folder have the same name.",
    "当前尝试最多保留 128 个文件，共 4 MiB。":
      "Each attempt can hold up to 128 files and 4 MiB in total.",
    "这句话不在当前尝试中，请刷新。":
      "That message isn't in this attempt. Refresh the page.",
    "已继续对话，可以从尝试列表找回旧版。":
      "The chat has continued. Open the previous version in Attempts.",
    "这次尝试已不存在。": "That attempt no longer exists.",
    "已是主线。": "This is already the main attempt.",
    "不能删除主线或当前尝试。": "You can't delete the main or current attempt.",
    "不支持的操作。": "Unsupported action.",
    "存档已满。请先下载结果并清理不再需要的尝试。":
      "Storage is full. Download your results and remove unused attempts.",
    "请从原生聊天打开 TimeSlip。": "Open TimeSlip from a QwenPaw chat.",
    "请求无效。": "Invalid request.",
    "暂时无法完成。请检查模型、会话及存储，刷新核对后再试。":
      "Check your model, session and storage. Refresh and try again.",
    "聊天工作区已改变，请刷新后再试。":
      "The workspace changed. Refresh and try again.",
    "会话已改变。": "The session changed.",
    "当前回复已结束。": "The reply has ended.",
    "这条聊天正在处理请求。": "This chat is processing a request.",
    "存档版本不兼容。": "Incompatible archive version.",
    "另一窗口已更新，刷新后再试。":
      "Another window updated this chat. Refresh and try again.",
    "请先开启回档。": "Enable rewind first.",
    "请确认清除。": "Confirm deletion first.",
    "当前会话未开启保护。": "Protection is off for this chat.",
    "请输入 64000 字符以内的文字。": "Enter up to 64,000 characters.",
    "这句话已经发送。": "This message was already sent.",
    "此环境未开放离线网页预览。":
      "Offline preview isn't available in this environment.",
    "文件不存在。": "File not found.",
    "请选择授权范围。": "Choose how long to allow access.",
    "工具授权已失效，请刷新后重新选择。":
      "Tool access expired. Refresh and choose again.",
    "工具配置无效。": "Invalid tool settings.",
    "请在输入框下选择正常的对话模型。":
      "Select a regular chat model below the composer.",
    "回复未完成，请重试。": "The reply was incomplete. Try again.",
    "模型未返回正文，文件和记忆保持不变。":
      "The model returned no text. Files and memory are unchanged.",
    "工具次数已达上限，未写入。":
      "Tool call limit reached. Changes were not saved.",
    "本次尝试没有开放该工具。": "That tool isn't available in this attempt.",
    "工具参数无效，未写入。": "Invalid tool arguments. Changes were not saved.",
    "临时会话已改变。": "The temporary session changed.",
    "临时会话尚未清理。": "The temporary session hasn't been cleared yet.",
    正在清理临时工具记录: "Clearing temporary tool records",
    "当前工具会话已失效。": "The tool session expired.",
    "审批已过期或与本轮不符。":
      "This approval expired or belongs to a different turn.",
    "审批未生效。": "Approval didn't take effect.",
    "审批不可用。": "Approval unavailable.",
    "正在连接 QwenPaw 工具": "Connecting to QwenPaw tools",
    "工具授权已过期或已停止。": "Tool access expired or was stopped.",
    "宿主工具未就绪。请刷新聊天或关闭扩展工具重试。":
      "Host tools aren't ready. Refresh the chat or disable external tools and try again.",
    "宿主未确认清除临时工具记录，可能留有工具返回内容。请先核实外部操作。":
      "The host didn't confirm cleanup. Tool results may remain. Check external actions first.",
    "临时工具会话未能清理，请检查宿主状态。":
      "Couldn't clear the temporary tool session. Check QwenPaw.",
    "宿主工具连接已停止。": "Disconnected from host tools.",
    "未收到工具结果，外部操作可能已执行，请先核实。":
      "No tool result received. An external action may have run. Check before retrying.",
    "本轮工具次数达到上限，未写入。":
      "Tool call limit reached for this turn. Changes were not saved.",
  };
  Q.chat.rightHeader.add(id, h(Header), { id: "timeslip.header", order: 10 });
})();
