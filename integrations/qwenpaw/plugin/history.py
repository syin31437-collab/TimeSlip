"""A per-conversation journal. Only nodes reachable from the cursor enter a turn."""

import hashlib
import json
import re
import time
from uuid import uuid4

MAX_SIZE = 32 * 1024 * 1024
MAX_TEXT = 1024 * 1024
MAX_QUESTION = 64000


class Refused(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise Refused(reason)


def stamp():
    return int(time.time() * 1000)


def uid():
    return uuid4().hex


def key_for(chat):
    return "timelines/v2/" + hashlib.sha256(chat.encode()).hexdigest() + ".json"


def new():
    return {
        "format": 2,
        "rev": "",
        "on": False,
        "current": "main",
        "seq": 0,
        "branches": {"main": {"name": "主线", "tip": "", "time": stamp()}},
        "nodes": {},
        "base": [],
        "undo": None,
    }


def path(state, tip=None):
    result = []
    if tip is None:
        tip = state["branches"][state["current"]]["tip"]
    while tip:
        node = state["nodes"][tip]
        result.append(node)
        tip = node["parent"]
        require(len(result) <= len(state["nodes"]), "存档链异常，已停止。")
    return result[::-1]


def files_of(rows):
    files = {}
    for row in rows:
        for name, content in row["changes"].items():
            if content is None:
                files.pop(name, None)
            else:
                files[name] = content
    return files


def check_name(name):
    require(
        isinstance(name, str)
        and 0 < len(name) <= 160
        and name == name.strip()
        and not re.search(r'[\x00-\x1f\\:*?"<>|]', name)
        and all(
            p not in ("", ".", "..") and not p.startswith(".") for p in name.split("/")
        ),
        "请使用普通的相对文件名。",
    )
    return name


def write(files, name, body):
    check_name(name)
    require(
        isinstance(body, str) and "\0" not in body and len(body.encode()) <= MAX_TEXT,
        "请使用 1 MiB 以内的文本文件。",
    )
    require(
        not any(
            other.startswith(name + "/") or name.startswith(other + "/")
            for other in files
        ),
        "文件与目录重名。",
    )
    files[name] = body
    require(
        len(files) <= 128
        and sum(len(v.encode()) for v in files.values()) <= 4 * MAX_TEXT,
        "当前尝试最多保留 128 个文件，共 4 MiB。",
    )


def view(s, busy=False):
    branches = []
    for bid, b in s["branches"].items():
        last = s["nodes"].get(b["tip"], {})
        branches.append(
            {
                "id": bid,
                "name": b["name"],
                "time": b["time"],
                "kind": last.get("kind", "chat"),
                "summary": last.get("q", "")[:60],
            }
        )
    rows = path(s)
    files = files_of(rows)
    return {
        "on": s["on"],
        "rev": s["rev"],
        "current": s["current"],
        "branches": branches,
        "busy": busy,
        "undo": bool(s["undo"]),
        "base": s["base"] if s["on"] else [],
        "rows": [{**r, "changes": list(r["changes"])} for r in rows] if s["on"] else [],
        "files": list(files) if s["on"] else [],
        "memory": rows[-1]["memory"] if s["on"] and rows else {},
    }


def branch(s, tip, why):
    s["seq"] += 1
    bid = uid()
    s["branches"][bid] = {"name": f"{why} {s['seq']}", "tip": tip, "time": stamp()}
    return bid


def add(s, q, a, changes, memory, model="", receipt="", kind="chat", actions=None):
    active = s["branches"][s["current"]]
    node = {
        "id": uid(),
        "parent": active["tip"],
        "time": stamp(),
        "q": q,
        "a": a,
        "kind": kind,
        "changes": changes,
        "memory": memory,
        "model": model,
        "receipt": receipt,
        "actions": actions or [],
    }
    s["nodes"][node["id"]] = node
    active.update(tip=node["id"], time=node["time"])
    s["undo"] = None


def change(s, op, target):
    all_branches = s["branches"]
    cur = s["current"]
    active = all_branches[cur]
    if op in ("slip", "fork"):
        point = next((r for r in path(s) if r["id"] == target), None)
        require(
            point is not None or (op == "fork" and target == "tip"),
            "这句话不在当前尝试中，请刷新。",
        )
        tip = point["parent"] if point else active["tip"]
        if op == "fork":
            s["current"] = branch(s, tip, "分支")
            s["undo"] = None
        else:
            s["undo"] = branch(s, active["tip"], "回档前")
            active.update(tip=tip, time=stamp())
    elif op == "undo":
        old = s["undo"]
        require(old in all_branches, "已继续对话，可以从尝试列表找回旧版。")
        active.update(tip=all_branches.pop(old)["tip"], time=stamp())
        s["undo"] = None
    elif op == "switch":
        require(target in all_branches, "这次尝试已不存在。")
        s.update(current=target, undo=None)
    elif op == "adopt":
        require(cur != "main", "已是主线。")
        branch(s, all_branches["main"]["tip"], "原主线")
        all_branches["main"].update(tip=active["tip"], time=stamp())
        del all_branches[cur]
        s.update(current="main", undo=None)
    elif op == "remove":
        require(
            target in all_branches and target not in ("main", cur),
            "不能删除主线或当前尝试。",
        )
        del all_branches[target]
        if target == s["undo"]:
            s["undo"] = None
        keep = {r["id"] for b in all_branches.values() for r in path(s, b["tip"])}
        s["nodes"] = {i: r for i, r in s["nodes"].items() if i in keep}
    elif op == "pause":
        s["on"] = False
    else:
        raise Refused("不支持的操作。")


def serialize(s):
    s["rev"] = uid()
    data = json.dumps(s, ensure_ascii=False, separators=(",", ":")).encode()
    require(len(data) <= MAX_SIZE, "存档已满。请先下载结果并清理不再需要的尝试。")
    return data
