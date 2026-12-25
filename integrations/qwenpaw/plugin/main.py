"""TimeSlip public SDK plugin. The command carries no user prompt or model output."""

import re

from qwenpaw.plugins.apps import HttpResponse, PawApp
from qwenpaw.plugins.commands import CommandResult, CommandSpec
from qwenpaw.plugins.messages import ContentBlock, Message

from . import relay, sandbox
from .engine import turn
from .history import (
    MAX_QUESTION,
    Refused,
    add,
    change,
    files_of,
    key_for,
    new,
    path,
    require,
    serialize,
    view,
    write,
)
from .permissions import Grants
from .toolbox import inventory

RECEIPT = "本轮由 TimeSlip 保护。请在原聊天中开启 TimeSlip 查看。"
EN_RECEIPT = (
    "Protected by TimeSlip. Open TimeSlip in the original chat to view this turn."
)


async def receipt(c, arg):
    # Only a language code and timestamp reach the normal chat. Older clients
    # sent a timestamp alone and expect the original Chinese receipt.
    text = EN_RECEIPT if arg.strip().startswith("en ") else RECEIPT
    return CommandResult(
        action="reply", message=Message("assistant", (ContentBlock(text=text),))
    )


class Plugin:
    def register(self, context):
        self.working = set()
        self.running = {}
        self.grants = Grants()
        self.bridge = relay.install(context)
        app = PawApp("TimeSlip", app_id="timeslip")
        app.route("/control", methods=("POST",), max_body_bytes=2200000)(self.control)
        context.register_app(app)
        context.register_command(
            CommandSpec(
                "timeslip",
                receipt,
                control=True,
                help_text="TimeSlip · Local receipt / 本地回执",
            )
        )

    async def control(self, c, r):
        headers = {"Cache-Control": "no-store"}
        try:
            require(
                r.headers.get("x-timeslip-action") == "1"
                and r.headers.get("content-type", "").split(";")[0]
                == "application/json",
                "请从原生聊天打开 TimeSlip。",
            )
            data = r.json()
            require(isinstance(data, dict), "请求无效。")
            out = await self.handle(c, r, data)
            return HttpResponse(out, headers=headers)
        except Refused as err:
            return HttpResponse({"error": str(err)}, status=409, headers=headers)
        except Exception as err:  # noqa: BLE001 - hide provider details at the HTTP boundary
            c.logger.error("TimeSlip: " + type(err).__name__)
            return HttpResponse(
                {"error": "暂时无法完成。请检查模型、会话及存储，刷新核对后再试。"},
                status=503,
                headers=headers,
            )

    async def handle(self, c, r, d):
        require(
            r.headers.get("x-agent-id", c.workspace_id) == c.workspace_id,
            "聊天工作区已改变，请刷新后再试。",
        )
        op = d.get("op")
        cid = r.headers.get("x-chat-id", "")
        if op == "ready" and not cid:
            return {"version": "2.2.0"}
        require(
            re.fullmatch("[a-zA-Z0-9_-]{1,160}", cid) and cid == d.get("chatId"),
            "会话已改变。",
        )
        # This call binds the selected main conversation to the authenticated owner.
        existing = await c.conversations.history(limit=100 if op == "enable" else 1)
        key = key_for(cid)
        ident = (c.workspace_id, c.user_id, c.channel, cid)
        if op in ("progress", "connect", "decision", "cancel", "released"):
            active = self.running.get(ident)
            if op == "progress" and not active:
                return {"idle": True}
            require(active is not None, "当前回复已结束。")
            return await active.control(c, d)
        reading = op in ("state", "read", "preview", "tools")
        if not reading:
            require(ident not in self.working, "这条聊天正在处理请求。")
            self.working.add(ident)
        try:
            s = await c.storage.aread_json(key, None)
            if s is None:
                s = new()
            require(s["format"] == 2, "存档版本不兼容。")
            if op == "state":
                return view(s, ident in self.working)
            require(d.get("rev", "") == s["rev"], "另一窗口已更新，刷新后再试。")
            if op == "tools":
                _, enabled, skills, _, strict, _ = await c.resources.run_sync(
                    inventory, c, d.get("denied")
                )
                return {
                    "skills": sorted(skills),
                    "shell": "execute_shell_command" in enabled,
                    "browser": "browser" in enabled,
                    "publicWeb": "web_fetch" in enabled,
                    "strict": strict,
                }
            if op == "grant":
                require(s["on"], "请先开启回档。")
                return self.grants.issue(
                    ident, s["rev"], d.get("scope"), d.get("device")
                )
            if op == "revoke":
                self.grants.revoke(ident, d.get("ticket"))
                return {"ok": True}
            if op == "erase":
                self.grants.live.pop(ident, None)
                require(d.get("confirm") == cid, "请确认清除。")
                await c.storage.adelete(key)
                return view(new())
            if op == "enable":
                if not s["rev"]:
                    s["base"] = [
                        {"role": m.role, "content": m.content}
                        for m in existing
                        if not (
                            m.role == "assistant"
                            and m.content.strip() in (RECEIPT, EN_RECEIPT)
                        )
                        and not m.content.startswith("/timeslip")
                    ]
                s["on"] = True
            require(s["on"], "当前会话未开启保护。")
            if op == "turn":
                q = d.get("q")
                rid = d.get("receipt")
                require(
                    isinstance(q, str)
                    and q.strip()
                    and len(q) <= MAX_QUESTION
                    and isinstance(rid, str)
                    and 0 < len(rid) <= 120,
                    "请输入 64000 字符以内的文字。",
                )
                require(
                    not any(x["receipt"] == rid for x in s["nodes"].values()),
                    "这句话已经发送。",
                )
                grant = self.grants.use(ident, d.get("ticket"), s["rev"])
                active = relay.Run(ident, rid, grant, d.get("level"))
                self.running[ident] = active
                try:
                    snapshot = await c.resources.run_sync(inventory, c, d.get("denied"))
                    async with active.open(c, self.bridge, snapshot[3]):
                        await turn(c, s, q, rid, d.get("model"), active, snapshot)
                        require(not active.closed, "已停止。")
                    require(not active.aborted, "已停止。")
                except BaseException:
                    self.grants.live.pop(ident, None)
                    raise
                finally:
                    self.running.pop(ident, None)
            elif op in ("read", "import", "preview"):
                rows = path(s)
                files = files_of(rows)
                name = d.get("name")
                if op == "preview":
                    snapshot = await c.resources.run_sync(inventory, c, d.get("denied"))
                    require(
                        "browser" in snapshot[1] and not snapshot[4],
                        "此环境未开放离线网页预览。",
                    )
                    require(isinstance(name, str) and name in files, "文件不存在。")
                    return {
                        "jpeg": await sandbox.inspect_page(
                            files, name, actions="", screenshot=True
                        )
                    }
                if op == "read":
                    require(name in files, "文件不存在。")
                    return {"name": name, "content": files[name]}
                write(files, name, d.get("content"))
                add(
                    s,
                    "导入 " + name,
                    "",
                    {name: files[name]},
                    rows[-1]["memory"] if rows else {},
                    kind="import",
                )
            elif op != "enable":
                change(s, op, d.get("target"))
            c.check_cancelled()
            await c.storage.awrite_bytes(key, serialize(s))
            if op == "turn":
                self.grants.advance(ident, grant, s["rev"])
                return {
                    **view(s),
                    "extensions": sorted(set(active.tools) - snapshot[5]),
                }
            self.grants.live.pop(ident, None)
            return view(s)
        finally:
            if not reading:
                self.working.discard(ident)


plugin = Plugin()
