"""An immutable, private Hermes checkpoint per completed turn. POSIX only."""

import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
import zipfile
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

FILES = ("state.db", "memories/MEMORY.md", "memories/USER.md", "managed.json")
HELP = """/slip peek QUESTION    只读提问，不保留本轮
/slip list             已完成的轮次
/slip fork N           在第 N 句之前另试，保留旧尝试
/slip back             返回上一次尝试
/slip branches         所有尝试及最近时间
/slip switch NAME      切换尝试
/slip adopt            采用当前尝试，保留原主线
/slip state            查看本地记忆、偏好和文件名
/slip read NAME        查看受管文件
/slip search WORDS     当前路径的 Hermes 历史检索
/exit                  退出，保留本地存档"""


class Timeline:
    def __init__(self, root, chat, source, python=sys.executable):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", chat):
            raise ValueError("Use letters, numbers, _ or - for --chat")
        self.root = Path(root).resolve() / chat
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.source = str(Path(source).resolve())
        self.python = str(python)
        self.index = self.root / "index.json"

    @contextmanager
    def locked(self):
        with (self.root / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = (
                json.loads(self.index.read_text())
                if self.index.exists()
                else {
                    "current": "main",
                    "branches": {"main": None},
                    "nodes": {},
                    "rev": "",
                    "previous": None,
                }
            )
            yield state

    def save(self, s):
        s["rev"] = uuid.uuid4().hex
        temp = self.root / "index.tmp"
        temp.write_text(json.dumps(s, ensure_ascii=False))
        os.replace(temp, self.index)

    def position(self):
        with self.locked() as s:
            return (
                self.root.name + " · " + s["current"] + " · " + str(len(self.path(s)))
            )

    def path(self, s):
        rows = []
        tip = s["branches"][s["current"]]
        while tip:
            rows.append(s["nodes"][tip])
            tip = rows[-1]["parent"]
            if len(rows) > len(s["nodes"]):
                raise ValueError("Invalid checkpoint graph")
        return rows[::-1]

    def archive(self, tip):
        if not re.fullmatch("[a-f0-9]{32}", tip):
            raise ValueError("Invalid checkpoint")
        return self.root / (tip + ".zip")

    def materialize(self, work, tip):
        home = work / ".hermes"
        home.mkdir(mode=0o700)
        if tip:
            with zipfile.ZipFile(self.archive(tip)) as z:
                for name in FILES:
                    if name not in z.namelist():
                        continue
                    target = home / name
                    target.parent.mkdir(exist_ok=True)
                    target.write_bytes(z.read(name))
                if not (home / "state.db").exists():
                    raise RuntimeError("Incomplete Hermes state")
        return home

    def worker(self, work, request):
        env = {
            "HOME": str(work),
            "HERMES_HOME": str(work / ".hermes"),
            "PATH": os.environ["PATH"],
            "NO_PROXY": "127.0.0.1,localhost",
            "PYTHONNOUSERSITE": "1",
            "TMPDIR": str(work),
        }
        cmd = [
            self.python,
            "-I",
            "-B",
            str(Path(__file__).with_name("worker.py")),
            self.source,
        ]
        try:
            result = subprocess.run(
                cmd,
                check=False,
                input=json.dumps(request),
                cwd=work,
                env=env,
                capture_output=True,
                text=True,
                timeout=360,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Hermes timeout. No new checkpoint.") from exc
        if result.returncode or not (work / "response.json").exists():
            # No raw HTTP errors, secrets or transcripts in CLI logs.
            message = (
                (work / "error.txt").read_text()
                if (work / "error.txt").exists()
                else "worker failed"
            )
            raise RuntimeError("Hermes: " + message + " (no new checkpoint)")
        return json.loads((work / "response.json").read_text())

    def turn(
        self,
        prompt,
        key,
        *,
        model="deepseek-flash",
        interval=10,
        peek=False,
        endpoint="https://api.deepseek.com/v1",
    ):
        if not prompt.strip() or len(prompt) > 64000 or interval < 1:
            raise ValueError("Invalid prompt or review interval")
        if endpoint != "https://api.deepseek.com/v1" and not (
            key == "synthetic-local"
            and re.fullmatch(r"http://127[.]0[.]0[.]1:[0-9]+/v1", endpoint)
        ):
            raise ValueError("Only use local fixtures with a dummy credential")
        with self.locked() as s:
            tip = s["branches"][s["current"]]
            rev = s["rev"]
            history = []
            for row in self.path(s):
                history.extend(
                    [
                        {"role": "user", "content": row["prompt"]},
                        {"role": "assistant", "content": row["answer"]},
                    ]
                )
        node = uuid.uuid4().hex
        with tempfile.TemporaryDirectory(prefix="ts-turn-") as tmp:
            work = Path(tmp).resolve()
            home = self.materialize(work, tip)
            out = self.worker(
                work,
                {
                    "op": "turn",
                    "key": key,
                    "model": model,
                    "endpoint": endpoint,
                    "prompt": prompt,
                    "history": history,
                    "interval": interval,
                    "node": node,
                    "peek": peek,
                },
            )
            if not out["answer"] or not (home / "state.db").is_file():
                raise RuntimeError("Missing reply or history. No new checkpoint.")
            with self.locked() as s:
                if rev != s["rev"]:
                    raise RuntimeError("Stale reply. The selected attempt changed.")
                if peek:
                    return dict(out, node=None)
                temp = self.root / (node + ".tmp")
                try:
                    with zipfile.ZipFile(
                        temp, "x", compression=zipfile.ZIP_DEFLATED
                    ) as z:
                        for name in FILES:
                            file = home / name
                            if file.is_file():
                                z.write(file, name)
                    os.replace(temp, self.archive(node))
                finally:
                    temp.unlink(missing_ok=True)
                s["nodes"][node] = {
                    "parent": tip,
                    "prompt": prompt,
                    "answer": out["answer"],
                    "time": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "review": out["review"],
                }
                s["branches"][s["current"]] = node
                self.save(s)
        return dict(out, node=node)

    def inspect(self, **search):
        with self.locked() as s:
            tip = s["branches"][s["current"]]
        with tempfile.TemporaryDirectory(prefix="ts-read-") as tmp:
            work = Path(tmp).resolve()
            home = self.materialize(work, tip)
            if search:
                return self.worker(work, {"op": "search", "search": search})

            def read(name, default=""):
                file = home / name
                return file.read_text() if file.exists() else default

            return {
                "memory": read("memories/MEMORY.md"),
                "user": read("memories/USER.md"),
                "files": json.loads(read("managed.json", "{}")),
            }

    def command(self, line):
        op, _, arg = line.removeprefix("/slip").strip().partition(" ")
        arg = arg.strip()
        if op in ("", "help"):
            return HELP
        if op == "search" and arg:
            return json.dumps(self.inspect(query=arg), ensure_ascii=False)
        if op in {"state", "read"}:
            data = self.inspect()
            if op == "read":
                if arg not in data["files"]:
                    raise ValueError("Unknown file")
                return data["files"][arg]
            data["files"] = list(data["files"])
            return json.dumps(data, ensure_ascii=False)
        with self.locked() as s:
            current = s["current"]
            branches = s["branches"]
            if op == "list":
                return (
                    "\n".join(
                        f"{i} · {row['time']} · {row['prompt'][:80]}"
                        for i, row in enumerate(self.path(s), 1)
                    )
                    or "No protected turns"
                )
            if op == "branches":
                rows = []
                for name, tip in branches.items():
                    row = s["nodes"].get(tip)
                    rows.append(
                        ("* " if name == current else "  ")
                        + name
                        + (
                            " · " + row["time"] + " · " + row["prompt"][:60]
                            if row
                            else " · start"
                        )
                    )
                return "\n".join(rows)
            if op == "fork":
                path = self.path(s)
                if not arg.isdecimal() or not 1 <= int(arg) <= len(path):
                    raise ValueError("Select a turn from /slip list")
                target = "try-" + str(len(branches))
                branches[target] = path[int(arg) - 1]["parent"]
            elif op in {"back", "switch"}:
                target = s["previous"] if op == "back" else arg
                if target not in branches:
                    raise ValueError("Select an attempt from /slip branches")
            elif op == "adopt" and current != "main":
                branches["main"], branches[current] = (
                    branches[current],
                    branches["main"],
                )
                target = "main"
            else:
                raise ValueError(HELP)
            s["previous"], s["current"] = current, target
            self.save(s)
            return "TimeSlip · " + target + " · " + str(len(self.path(s))) + " turns"
