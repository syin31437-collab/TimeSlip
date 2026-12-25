"""Use a scoped, local SDK provider to request tools from the native runner.

The provider receives the native session, but never forwards its prompt. Only
the exposed schema and the matching tool result go to the protected model.
No provider keys, driver configs or SDK internals are read. No global slot changes.
"""

import asyncio
import json
import re
import time
from contextlib import asynccontextmanager
from uuid import uuid4

from qwenpaw.plugins.apps import ChatRequest
from qwenpaw.plugins.messages import ContentBlock
from qwenpaw.plugins.providers import ModelChunk, ModelInfo, ProviderSpec

from .history import Refused, require

PROVIDER = "timeslip-relay"
MODEL = "timeslip-host-tools"
STOP = ModelChunk(
    content=(ContentBlock(text="TimeSlip · Tool request ended / 工具请求已结束。"),),
    is_last=True,
)


def install(context):
    bridge = Bridge()
    context.register_provider(
        ProviderSpec(
            id=PROVIDER,
            label="TimeSlip · Tool relay / 内部工具通道",
            generate=bridge.generate,
            models=(
                ModelInfo(
                    id=MODEL,
                    name="TimeSlip · Tools only / 工具通道（不用于对话）",
                    is_free=True,
                    max_input_length=131072,
                ),
            ),
            require_api_key=False,
            is_local=True,
        )
    )
    return bridge


def exposed(schema, sources, device):
    fn = schema.get("function", {})
    name = fn.get("name", "")
    if name == "web_search":
        return name
    if device and name in ("browser", "desktop_screenshot"):
        return "host_browser" if name == "browser" else name
    if not re.fullmatch(r"[A-Za-z0-9_-]+__[A-Za-z0-9_-]+", name):
        return None
    # Match an installed MCP card name. A display-name alias carries the
    # stable key in the signature that the host appends to its description.
    desc = fn.get("description", "")
    if any(
        name.startswith(k + "__") or desc.endswith("Stable MCP client key: " + k + ".")
        for k in sources
    ):
        return name
    return None


class Bridge:
    def __init__(self):
        self.sessions = {}

    async def generate(self, c, request):
        t = self.sessions.get((c.workspace_id, c.session_id))
        if (
            not t
            or t.closed
            or request.model_id != MODEL
            or c.identity.user_id != t.owner
            or c.identity.channel != t.channel
        ):
            return ModelChunk(
                content=(
                    ContentBlock(
                        text="Choose a chat model. This channel is for TimeSlip tools only. 请在对话中选择普通模型。此通道只用于 TimeSlip 的临时工具请求。"
                    ),
                ),
                is_last=True,
            )
        return await t.respond(request)


class Run:
    def __init__(self, ident, receipt, grant, level=None):
        self.review = str(level or "").upper() in {"STRICT", "SMART", "JEV"}
        self.local_task = None
        self.owner = ident[1]
        self.channel = ident[2]
        self.receipt = receipt
        self.grant = grant
        self.active = ""
        self.actions = []
        self.ready = asyncio.Event()
        self.send = asyncio.Queue()
        self.recv = asyncio.Queue()
        self.local_sid = None
        self.session = None
        self.started = False
        self.closed = False
        self.aborted = False
        self.releasing = False
        self.released = asyncio.Event()
        self.outstanding = None
        self.nonce = "TimeSlip " + uuid4().hex
        self.tools = {}
        self.schemas = []
        self.task = None

    def alive(self):
        return not self.closed and self.grant and time.monotonic() < self.grant.deadline

    async def approve_local(self, c, name, args):
        self.local_sid = "tool-" + uuid4().hex
        try:
            self.local_task = c.resources.task(
                c.request_approval(
                    "TimeSlip · " + name,
                    session_id=self.local_sid,
                    summary=json.dumps(args, ensure_ascii=False)[:2000],
                    timeout=120,
                ),
                description="TimeSlip approval",
            )
            try:
                return await self.local_task
            except asyncio.CancelledError:
                if self.closed:
                    raise Refused("已停止。") from None
                raise
        finally:
            self.local_task = None
            self.local_sid = None

    async def control(self, c, d):
        op = d["op"]
        require(self.receipt == d.get("receipt"), "当前回复已结束。")
        if op == "released":
            require(
                self.releasing and self.session and d.get("id") == self.session.id,
                "临时会话已改变。",
            )
            require(
                # Checking c.sessions() would create a default app conversation.
                # This SDK call must find no remaining owned entry with this ID.
                not await c.delete_session(self.session.id),
                "临时会话尚未清理。",
            )
            self.released.set()
            return {"ok": True}
        if op == "progress" and self.releasing and self.session:
            return {"release": self.session.id, "name": "正在清理临时工具记录"}
        if op == "cancel":
            self.aborted = True
            self.closed = True
            self.ready.set()
            self.recv.put_nowait(("ended", None))
            self.send.put_nowait(None)
            if self.local_task and not self.local_task.done():
                self.local_task.cancel()
            if self.task and not self.task.done():
                self.task.cancel()
            return {"ok": True}
        if op == "connect":
            require(
                self.session
                and self.alive()
                and d.get("id") == self.session.id
                and d.get("model") == MODEL
                and d.get("provider_id") == PROVIDER,
                "当前工具会话已失效。",
            )
            self.ready.set()
            return {"ok": True}
        info = {"name": self.active, "actions": self.actions}
        if self.local_sid or (self.session and self.alive()):
            if not self.local_sid and not self.ready.is_set():
                info["connect"] = {
                    "id": self.session.id,
                    "provider_id": PROVIDER,
                    "model": MODEL,
                }
            else:
                sid = self.local_sid or self.session.session_id
                pending = await c.approvals(sid)
                if op == "decision":
                    require(
                        (self.local_sid or self.alive())
                        and type(d.get("approved")) is bool
                        and any(
                            a.request_id == d.get("id")
                            and (self.local_sid or a.session_id == sid)
                            for a in pending
                        ),
                        "审批已过期或与本轮不符。",
                    )
                    ok = await c.resolve_approval(
                        d["id"], approved=d["approved"], scope="exact"
                    )
                    require(ok, "审批未生效。")
                    return {"ok": True}
                info["approvals"] = [
                    {
                        "id": a.request_id,
                        "source": a.display.tool_source or a.name,
                        "title": a.display.tool_display_name or a.name,
                        "details": a.display.exact_target or a.result_summary,
                        "args": self.outstanding[2][:6000] if self.outstanding else "",
                    }
                    for a in pending
                    if (self.local_sid or a.session_id == sid)
                ]
        require(op == "progress", "审批不可用。")
        return info

    async def respond(self, request):
        if not self.alive():
            return STOP
        current = {t.get("function", {}).get("name") for t in request.tools}
        if not self.started:
            if (
                not request.messages
                or request.messages[-1].role != "user"
                or not any(
                    # QwenPaw prepends first-use guidance to a new workspace.
                    # Accept only an exact, final standalone nonce; no host text
                    # from the tool session is copied into the protected prompt.
                    b.type == "text"
                    and (b.text or "").rsplit("\n\n", 1)[-1] == self.nonce
                    for b in request.messages[-1].content
                )
            ):
                return STOP
            self.started = True
            for schema in request.tools:
                alias = exposed(schema, self.sources, self.grant.device)
                if not alias or alias in self.tools:
                    continue
                fn = schema["function"]
                self.tools[alias] = fn["name"]
                self.schemas.append(
                    {"type": "function", "function": {**fn, "name": alias}}
                )
            self.recv.put_nowait(("ready", None))
        elif self.outstanding:
            callid, name, _ = self.outstanding
            found = [
                b
                for m in request.messages
                for b in m.content
                if b.type == "tool_result" and b.id == callid and b.name == name
            ]
            if len(found) != 1:
                return STOP
            result = found[0]
            self.outstanding = None
            self.recv.put_nowait(("result", result))
        else:
            return STOP
        command = await self.send.get()
        if command is None or not self.alive():
            return STOP
        callid, name, args = command
        if name not in current or name not in self.tools.values():
            return STOP
        self.outstanding = command
        return ModelChunk(
            content=(
                ContentBlock(type="tool_call", id=callid, name=name, arguments=args),
            ),
            is_last=True,
        )

    async def start(self, c):
        try:
            await c.chat(ChatRequest(self.nonce, session_id=self.session.session_id))
        except Exception as exc:  # noqa: BLE001 - model/driver exceptions may include secrets
            c.logger.error("Tool session: " + type(exc).__name__)
        finally:
            self.recv.put_nowait(("ended", None))

    @asynccontextmanager
    async def open(self, c, bridge, sources):
        if not self.grant:
            yield
            return
        self.sources = sources
        self.active = "正在连接 QwenPaw 工具"
        self.session = await c.create_session(
            name="TimeSlip · Temporary tools / 临时工具"
        )
        key = (c.workspace_id, self.session.session_id)
        bridge.sessions[key] = self
        try:
            await asyncio.wait_for(self.ready.wait(), 18)
            require(self.alive(), "工具授权已过期或已停止。")
            self.task = c.resources.task(
                self.start(c), description="TimeSlip host tools"
            )
            kind, _ = await asyncio.wait_for(self.recv.get(), 42)
            require(kind == "ready", "宿主工具未就绪。请刷新聊天或关闭扩展工具重试。")
            self.active = ""
            yield
        finally:
            self.closed = True
            self.send.put_nowait(None)
            try:
                if self.task and not self.task.done():
                    try:
                        await asyncio.wait_for(asyncio.shield(self.task), 5)
                    except TimeoutError:
                        self.task.cancel()
                    except asyncio.CancelledError:
                        if (
                            not self.task.cancelled()
                            or asyncio.current_task().cancelling()
                        ):
                            raise
            finally:
                bridge.sessions.pop(key, None)
                try:
                    if self.task is not None:
                        # In 2.3.1 the SDK's delete_session removes the chat entry
                        # but leaves the tool transcript in the host's catalog.
                        # Let the connected console use the full chat deletion API.
                        self.releasing = True
                        try:
                            await asyncio.wait_for(self.released.wait(), 9)
                        except TimeoutError as exc:
                            await c.delete_session(self.session.id)
                            raise Refused(
                                "宿主未确认清除临时工具记录，可能留有工具返回内容。请先核实外部操作。"
                            ) from exc
                    elif not await c.delete_session(self.session.id):
                        raise Refused("临时工具会话未能清理，请检查宿主状态。")
                finally:
                    self.session = None

    async def invoke(self, name, args):
        require(
            self.alive() and name in self.tools and not self.task.done(),
            "宿主工具连接已停止。",
        )
        self.send.put_nowait(
            (
                "ts_" + uuid4().hex,
                self.tools[name],
                json.dumps(args, ensure_ascii=False),
            )
        )
        kind, result = await asyncio.wait_for(self.recv.get(), 210)
        require(
            kind == "result" and self.alive(),
            "未收到工具结果，外部操作可能已执行，请先核实。",
        )
        if isinstance(result.output, str):
            text = result.output[:48000]
        else:
            text = "\n".join(b.text for b in result.output if b.text)[:48000]
            images = [
                b
                for b in result.output
                if b.type == "image"
                and b.attachment
                and b.attachment.url.startswith("data:image/")
                and len(b.attachment.url) < 3_000_000
            ]
            if images:
                return (ContentBlock(text=text), images[0]), result.state == "success"
        return text or "宿主没有返回文本结果。", result.state == "success"
