"""Human commands never enter prompts. Only the detached view reaches the tool loop."""

import re
from functools import partial

from .engine import complete, generate, notes
from .store import Archive, UserError, encode


class Conversation:
    def __init__(self, services, name):
        self.services = services
        self.archive = Archive(services, name)
        self.name = name
        self.mode = services.state.get("language", "auto")

    def ui(self, en, zh):
        lang = (
            self.services.host_settings.get("display.language")
            if self.mode == "auto"
            else self.mode
        )
        return zh if str(lang).lower().replace("_", "-").split("-")[0] == "zh" else en

    def language(self, value):
        if value:
            if value not in ("auto", "zh", "en"):
                raise UserError("/slip lang auto|en|zh")
            self.services.state.set("language", value)
            self.mode = value
        return (
            self.ui("Language", "语言")
            + " · "
            + self.mode
            + " · "
            + self.ui("English", "简体中文")
        )

    def position(self):
        view = self.archive.view()
        return f"{self.name} · {view.branch} · {len(view.rows)}"

    def inspect(self, **search):
        view = self.archive.view()
        if search:
            return view.search(**search)
        return {**notes(view.state), "files": view.state["files"]}

    def turn(self, prompt, *, model="deepseek-flash", interval=10, peek=False):
        if not re.fullmatch("deepseek-[a-zA-Z0-9._-]{1,60}", model):
            raise UserError("Use a DeepSeek model ID / 请使用 DeepSeek 模型 ID")
        view = self.archive.view()
        result = generate(
            view, prompt, partial(complete, self.services, model), interval, peek
        )
        node = self.archive.finish(view, prompt, result["answer"], peek)
        return dict(result, node=node)

    def respond(self, line, *, interval=10, model="deepseek-flash"):
        head, _, tail = line.strip().partition(" ")
        if head == "/slip":
            op, _, arg = tail.strip().partition(" ")
            arg = arg.strip()
            if op != "peek":
                return self.command(op, arg)
            if not arg:
                raise UserError("/slip peek QUESTION")
            line = arg
        result = self.turn(line, interval=interval, model=model, peek=head == "/slip")
        return result["answer"] + (
            self.ui(" [notes reviewed]", " [已提炼记忆]") if result["review"] else ""
        )

    def command(self, op, arg=""):
        if op in ("", "help"):
            return (
                self.ui(
                    "DeepSeek requests and note reviews may incur charges. Local commands are free.",
                    "提问和记忆提炼会调用 DeepSeek，可能产生费用。本地命令不调用模型。",
                )
                + "\n"
                + "\n".join(
                    f"/slip {cmd:<22}" + self.ui(en, zh)
                    for cmd, en, zh in [
                        ("list", "List turns", "列出轮次"),
                        ("fork N", "Try again before turn N", "从第 N 轮之前另试"),
                        ("branches", "List attempts", "列出尝试"),
                        ("switch NAME", "Choose an attempt", "切换尝试"),
                        ("adopt", "Make main, keep the old one", "采用，保留原主线"),
                        ("back", "Previous attempt", "返回上次尝试"),
                        (
                            "state",
                            "Notes, preferences and file names",
                            "记忆、偏好与文件名",
                        ),
                        ("read NAME", "Read a managed text", "读取受管文本"),
                        ("search WORDS", "Search this attempt", "检索当前尝试"),
                        (
                            "peek QUESTION",
                            "Ask without saving (paid)",
                            "只读提问（付费）",
                        ),
                        ("lang auto|en|zh", "Change language", "切换语言"),
                    ]
                )
                + "\n/exit"
            )
        if op == "lang":
            return self.language(arg)
        if op == "branches":
            return "\n".join(
                ("* " if selected else "  ")
                + name
                + " · "
                + (stamp + " · " + prompt[:60] if stamp else self.ui("start", "起点"))
                for name, selected, stamp, prompt in self.archive.branches()
            )
        if op == "list":
            return "\n".join(
                f"{n} · {r['time']} · {r['prompt'][:80]}"
                for n, r in enumerate(self.archive.view().rows, 1)
            ) or self.ui("No protected turns", "还没有受保护的轮次")
        if op == "search" and arg:
            return encode(self.inspect(query=arg))
        if op in {"state", "read"}:
            data = self.inspect()
            if op == "read":
                return data["files"].get(arg, self.ui("Unknown file", "找不到该文件"))
            data["files"] = list(data["files"])
            return encode(data)
        return "TimeSlip · " + self.archive.move(op, arg)
