"""Per-turn tools. A model-provided name is never resolved against the host."""

import json
import os
import re
import stat
from datetime import datetime
from fnmatch import fnmatchcase
from itertools import islice
from pathlib import Path

from . import sandbox
from .history import Refused, check_name, require, write


def schema(name, description, required=(), **fields):
    properties = {k: {"type": v} for k, v in fields.items()}
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "required": list(required),
                "properties": properties,
                "additionalProperties": False,
            },
        },
    }


TOOLS = (
    schema(
        "read_file",
        "读取当前文本文件。用 . 列文件，skills/技能名 列已启用技能的只读资源。",
        ("path",),
        path="string",
    ),
    schema(
        "write_file",
        "写入或完整替换当前尝试的 UTF-8 文本文件。",
        ("path", "content"),
        path="string",
        content="string",
    ),
    schema(
        "edit_file",
        "精确替换文本中唯一匹配的一段。",
        ("path", "old_text", "new_text"),
        path="string",
        old_text="string",
        new_text="string",
    ),
    schema(
        "append_file",
        "在当前尝试的文本文件末尾追加内容。",
        ("path", "content"),
        path="string",
        content="string",
    ),
    schema("glob_search", "按相对路径通配符列出当前尝试的文件。", pattern="string"),
    schema(
        "grep_search",
        "在当前尝试中搜索字面文本，返回行号和匹配行。",
        ("pattern",),
        pattern="string",
        glob="string",
    ),
    schema(
        "remember",
        "在当前尝试中记录用户明确要求保存的事实。",
        ("key", "value"),
        key="string",
        value="string",
    ),
    schema(
        "memory_search",
        "查询当前尝试的专属记忆。空查询列出全部，多个关键词用空格分隔，返回至少匹配一个词的条目，匹配多的在前。",
        ("query",),
        query="string",
    ),
    schema("get_current_time", "当前本地日期与时间。"),
    schema(
        "execute_shell_command",
        "在无网络的一次性 Linux Docker 中运行，最长 12 秒。只带入当前尝试的项目文本。Python 和 Node 分开，成功时带回文本变更，不可访问主机。",
        ("command",),
        command="string",
    ),
    schema(
        "web_fetch",
        "读取公开的 HTTP(S) 文本页面，不带登录信息，禁止内网。",
        ("url",),
        url="string",
    ),
    *[
        schema(
            n,
            "用一次性离线 Chromium 查看当前尝试的 HTML。actions 为逗号分隔的 scroll:8,click:100/200,key:PageDown 等，返回位置、标题、文本和报错。",
            file_path="string",
            actions="string",
            width="integer",
            height="integer",
        )
        for n in ("browser", "computer")
    ],
)


def read_fixed(root, parts, limit):
    """POSIX no-follow traversal. Only trusted, fixed paths and enumerated skills."""
    if not hasattr(os, "O_NOFOLLOW") or os.open not in os.supports_dir_fd:
        raise OSError("目录隔离不可用")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(root, flags)
    try:
        for part in parts[:-1]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        leaf = os.open(
            parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd
        )
        with os.fdopen(leaf, "rb") as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > limit:
                raise ValueError("文件不可用")
            data = f.read(limit + 1)
            if len(data) > limit or b"\x00" in data:
                raise ValueError("非文本")
            return data.decode("utf-8")
    finally:
        os.close(fd)


def skill_reader(root, name, relative):
    check_name(name)
    if "/" in name:
        raise ValueError
    path = check_name(relative)
    if path != "SKILL.md" and (
        path.split("/")[0]
        not in ("references", "scripts", "assets", "examples", "templates")
        or Path(path).suffix.lower()
        not in (
            ".md",
            ".txt",
            ".rst",
            ".py",
            ".js",
            ".ts",
            ".json",
            ".csv",
            ".html",
            ".css",
            ".sh",
            ".yaml",
            ".yml",
        )
    ):
        raise ValueError
    return read_fixed(root, ["skills", name, *path.split("/")], 256 * 1024)


def skill_list(root, name):
    base = root / "skills" / name
    if (root / "skills").is_symlink() or base.is_symlink():
        return []
    result = ["SKILL.md"]
    remaining = 240
    for here, dirs, files in os.walk(base, followlinks=False):
        rel = Path(here).relative_to(base)
        dirs[:] = [
            d
            for d in dirs
            if not d.startswith(".")
            and len(rel.parts) < 4
            and (
                rel.parts
                or d in ("references", "scripts", "assets", "examples", "templates")
            )
        ][:24]
        for f in files:
            remaining -= 1
            if remaining < 0:
                return result
            item = (rel / f).as_posix()
            if item == "SKILL.md":
                continue
            try:
                skill_reader(root, name, item)
            except (OSError, ValueError, Refused):
                continue
            result.append(item)
    return sorted(result)


def skill_catalog(root, channel):
    summary = {}
    try:
        entries = json.loads(read_fixed(root, ["skill.json"], 2 * 1024**2)).get(
            "skills", {}
        )
    except (OSError, ValueError, AttributeError):
        return summary
    if not isinstance(entries, dict):
        return summary
    for name, entry in islice(entries.items(), 512):
        if not isinstance(entry, dict) or entry.get("enabled") is not True:
            continue
        channels = entry.get("channels") or ["all"]
        if not isinstance(channels, list) or (
            "all" not in channels and channel not in channels
        ):
            continue
        try:
            text = skill_reader(root, name, "SKILL.md")
            header = text.split("---", 2)[1] if text.startswith("---") else ""
            desc = re.search(r"(?m)^description:[ \t]*(.*)$", header)
            summary[name] = desc[1][:120] if desc else ""
        except (Refused, OSError, ValueError):
            continue
    return summary


def inventory(c, extra=None):
    root = c.workspace_ops.directory
    require(
        extra is None
        or (isinstance(extra, list) and all(isinstance(t, str) for t in extra)),
        "工具配置无效。",
    )
    denied = set(extra or ())
    try:
        cfg = json.loads(read_fixed(root, ["agent.json"], 4 * 1024**2))
        flags = cfg["tools"]["builtin_tools"]
        security = cfg.get("security")
        # A newly created workspace may only inherit the host policy.
        # External calls also run through the native approval engine.
        if security is None:
            if extra is None:
                raise ValueError("Missing inherited policy")
        else:
            denied.update(security["tool_guard"].get("denied_tools") or ())
        allowed = {
            n
            for n, v in flags.items()
            if isinstance(v, dict) and v.get("enabled") is True
        } - denied
        strict = str(cfg.get("approval_level")).upper() in {"STRICT", "SMART", "JEV"}
        skills = {} if denied & {"skill", "Skill"} else skill_catalog(root, c.channel)
    except (KeyError, TypeError, ValueError, OSError, AttributeError):
        # Keep v2's private document tools if the host's optional descriptors
        # are unavailable. Do not enable system integrations on unknown hosts.
        allowed = {"read_file", "write_file"} - denied
        strict = True
        skills = {}
    sources = set()
    directory = root / "drivers" / "mcp"
    if not directory.parent.is_symlink() and not directory.is_symlink():
        try:
            sources = {p.stem for p in directory.glob("*.yaml") if not p.is_symlink()}
        except OSError:
            pass
    allowed.update({"remember", "memory_search"} - denied)
    if not sandbox.docker_cli() or not sandbox.docker_socket():
        allowed.discard("execute_shell_command")
    if "browser" in allowed and "computer" not in denied:
        allowed.add("computer")
    return root, allowed, skills, sources, strict, denied


class Toolbox:
    def __init__(self, c, run, snapshot, files, mem):
        self.c = c
        self.run = run
        self.root, self.allowed, self.skills, self.sources, self.strict, self.denied = (
            snapshot
        )
        self.files = files
        self.mem = mem
        self.schemas = [t for t in TOOLS if t["function"]["name"] in self.allowed]
        if self.skills:
            self.schemas.append(
                schema(
                    "Skill",
                    "读取启用技能的说明与只读资料目录。技能无法授予工具权限。",
                    ("skill",),
                    skill="string",
                )
            )
        self.schemas.extend(
            t for t in run.schemas if t["function"]["name"] not in self.denied
        )
        self.names = {t["function"]["name"] for t in self.schemas}

    def skill(self, name, rel=""):
        require(
            name in self.skills and name in skill_catalog(self.root, self.c.channel),
            "该技能未开启。",
        )
        if rel:
            return skill_reader(self.root, name, rel)[:48000]
        return [f"skills/{name}/{f}" for f in skill_list(self.root, name)]

    async def use(self, name, a):
        require(name in self.names and isinstance(a, dict), "工具未获授权。")
        external = name in self.run.tools
        if (
            self.run.review or (self.strict and not external)
        ) and not await self.run.approve_local(self.c, name, a):
            return "用户未批准本次工具调用。", False
        if external:
            return await self.run.invoke(name, a)
        if name == "Skill":
            skill = a["skill"]
            content = await self.c.resources.run_sync(self.skill, skill, "SKILL.md")
            refs = await self.c.resources.run_sync(self.skill, skill)
            return content + "\n资料目录：" + json.dumps(refs, ensure_ascii=False), True
        if name == "execute_shell_command":
            result = await sandbox.isolated_shell(
                self.c.resources, self.files, a["command"]
            )
            return json.dumps(result, ensure_ascii=False), not result["exit"]
        if name in ("browser", "computer"):
            result = await sandbox.inspect_page(
                self.files,
                a.get("file_path", "index.html"),
                a.get("actions", ""),
                a.get("width", 1280),
                a.get("height", 800),
            )
            return json.dumps(result, ensure_ascii=False), True
        if name == "web_fetch":
            from .web import fetch

            return await fetch(a["url"]), True
        if name == "get_current_time":
            return datetime.now().astimezone().isoformat(timespec="seconds"), True
        if name == "memory_search":
            q = a["query"].strip().casefold()
            terms = set(q.split()[:32])
            hits = []
            for key, value in self.mem.items():
                entry = (key + " " + value).casefold()
                score = sum(term in entry for term in terms)
                if score or not terms:
                    hits.append((score, key, value))
            found = {key: value for _, key, value in sorted(hits, reverse=True)}
            return json.dumps(found, ensure_ascii=False)[:32000], True
        if name == "remember":
            k, v = a["key"], a["value"]
            require(
                isinstance(k, str)
                and 0 < len(k) <= 80
                and isinstance(v, str)
                and len(v) <= 2048
                and (k in self.mem or len(self.mem) < 64),
                "记忆过长或已满。",
            )
            self.mem[k] = v
            return "已暂存", True
        if name == "glob_search":
            return json.dumps(
                [p for p in self.files if fnmatchcase(p, a.get("pattern", "*"))],
                ensure_ascii=False,
            ), True
        if name == "grep_search":
            hits = []
            for p, v in self.files.items():
                if not fnmatchcase(p, a.get("glob", "*")):
                    continue
                for i, line in enumerate(v.splitlines(), 1):
                    if a["pattern"] in line:
                        hits.append(f"{p}:{i} {line[:300]}")
                        if len(hits) >= 80:
                            break
                if len(hits) >= 80:
                    break
            return "\n".join(hits) or "未匹配", True
        path = a.get("path", a.get("file_path", ""))
        if name == "read_file" and path in (".", "./"):
            return json.dumps(list(self.files), ensure_ascii=False), True
        path = check_name(path.removeprefix("./").removeprefix("TimeSlipFiles/"))
        if name == "read_file":
            if path in self.files:
                return self.files[path], True
            if path.startswith("skills/"):
                skill, _, rel = path[7:].partition("/")
                content = await self.c.resources.run_sync(self.skill, skill, rel)
                return content if isinstance(content, str) else json.dumps(
                    content, ensure_ascii=False
                ), True
            return "未找到该文件", False
        if name == "edit_file":
            old, new = a["old_text"], a["new_text"]
            text = self.files.get(path, "")
            if not old or text.count(old) != 1:
                return "请先读文件并提供唯一匹配的原文。", False
            body = text.replace(old, new, 1)
        elif name == "append_file":
            body = self.files.get(path, "") + a["content"]
        elif name == "write_file":
            body = a["content"]
        else:
            raise Refused("工具未获授权。")
        write(self.files, path, body)
        return "文件已暂存", True
