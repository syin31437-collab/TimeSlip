"""Human interface only. The worker never receives the language preference."""

import os
import tempfile
from pathlib import Path

MODES = ("auto", "en", "zh")
COMMANDS = (
    ("peek QUESTION", "Ask without saving this turn", "只读提问，不保留本轮"),
    ("list", "List completed turns", "列出已完成的轮次"),
    (
        "fork N",
        "Try again before turn N and keep the original",
        "在第 N 句之前另试，保留原对话",
    ),
    ("back", "Return to the previous attempt", "返回上一次尝试"),
    ("branches", "List attempts and their last activity", "列出所有尝试及最近时间"),
    ("switch NAME", "Open an attempt", "切换尝试"),
    (
        "adopt",
        "Make this attempt the main one and keep the old main",
        "采用当前尝试，保留原主线",
    ),
    ("state", "Show memory, profile and file names", "查看本地记忆、偏好和文件名"),
    ("read NAME", "Read a managed file", "查看受管文件"),
    (
        "search WORDS",
        "Search this attempt's Hermes history",
        "检索当前尝试的 Hermes 历史",
    ),
    (
        "lang auto|en|zh",
        "Follow Hermes, use English or use Chinese",
        "跟随 Hermes、英文或简体中文",
    ),
)

ZH = {
    "Start or resume a protected Hermes chat": "开启或继续受保护的 Hermes 对话",
    "Independent protected conversation": "独立的受保护对话",
    "One prompt or /slip command, then exit": "执行一条提问或 /slip 命令后退出",
    "Hermes memory review cadence (turns)": "Hermes 记忆提炼间隔（轮）",
    "DeepSeek model id": "DeepSeek 模型 ID",
    "Save the interface language for this Hermes profile": "保存当前 Hermes 配置下的界面语言",
    "Use letters, numbers, _ or - for --chat": "--chat 仅支持 1 到 64 个英文字母、数字、下划线或短横线",
    "Configure the DeepSeek provider first.": "请先配置 DeepSeek 服务。",
    "Set DEEPSEEK_API_KEY for the Hermes CLI.": "请为 Hermes CLI 设置 DEEPSEEK_API_KEY。",
    "Invalid checkpoint graph": "存档链异常",
    "Invalid checkpoint": "存档无效",
    "Incomplete Hermes state": "Hermes 存档不完整",
    "Hermes timeout. No new checkpoint.": "Hermes 超时，本轮未保存。",
    "Invalid prompt or review interval": "提问内容或记忆提炼间隔无效",
    "Only use local fixtures with a dummy credential": "本地测试仅允许使用模拟凭据",
    "Missing reply or history. No new checkpoint.": "缺少回复或历史记录，本轮未保存。",
    "Stale reply. The selected attempt changed.": "当前尝试已切换，过期回复未保存。",
    "Unknown file": "找不到该文件",
    "No protected turns": "还没有受保护的轮次",
    "Select a turn from /slip list": "请从 /slip list 中选择一轮",
    "Select an attempt from /slip branches": "请从 /slip branches 中选择一次尝试",
    "Use /slip lang auto, en or zh": "请使用 /slip lang auto、en 或 zh",
    "Could not save your language preference.": "无法保存语言偏好。",
}


def host_language():
    try:
        from agent.i18n import get_language

        return get_language()
    except ImportError:  # Standalone storage tests, outside the Hermes runtime.
        return os.getenv("HERMES_LANGUAGE", "en")


class Language:
    def __init__(self, root):
        self.file = Path(root) / ".language"
        try:
            choice = self.file.read_text(encoding="ascii").strip()
        except (OSError, UnicodeError):
            choice = "auto"
        self.mode = choice if choice in MODES else "auto"

    @property
    def zh(self):
        lang = host_language() if self.mode == "auto" else self.mode
        return lang.lower().replace("_", "-").split("-")[0] == "zh"

    def __call__(self, english, chinese=None):
        if self.zh:
            return chinese or ZH.get(english, english)
        return english

    def select(self, choice=""):
        if choice and choice not in MODES:
            raise ValueError(self("Use /slip lang auto, en or zh"))
        if choice:
            try:
                self.file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(
                    dir=self.file.parent, delete=False
                ) as tmp:
                    tmp.write(choice.encode("ascii"))
                try:
                    os.replace(tmp.name, self.file)
                finally:
                    Path(tmp.name).unlink(missing_ok=True)
            except OSError as exc:
                raise RuntimeError(
                    self("Could not save your language preference.")
                ) from exc
            self.mode = choice
        label = self("English", "简体中文")
        if self.mode == "auto":
            label = self("Follow Hermes", "跟随 Hermes") + " · " + label
        return self("Language", "语言") + " · " + label + "  /slip lang auto|en|zh"

    def help(self):
        rows = [(f"/slip {cmd}", self(en, zh)) for cmd, en, zh in COMMANDS]
        rows.append(
            ("/exit", self("Exit and keep saved attempts", "退出，保留本地存档"))
        )
        return "\n".join(f"{cmd:<24}{label}" for cmd, label in rows)
