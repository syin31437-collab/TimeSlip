"""Only the human CLI can navigate. A model call gets one detached View."""

import json
import re
import sqlite3
import uuid
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


class UserError(ValueError):
    """A fixed, non-sensitive message suitable for terminal display."""


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


@dataclass
class View:
    rev: int
    branch: str
    rows: list
    state: dict

    def search(
        self, *, query="", session_id=None, around_message_id=None, sort="newest"
    ):
        # No profile selector, ambient sessions, global ranking or archive handle.
        if session_id is not None or around_message_id is not None:
            for row in self.rows:
                if session_id == row["session_id"] and around_message_id in (
                    None,
                    1,
                    2,
                ):
                    return {"success": True, "results": [row]}
            return {"success": False, "results": []}
        if (
            not isinstance(query, str)
            or len(query) > 512
            or sort not in ("oldest", "newest")
        ):
            return {"success": False, "results": []}
        needle = query.strip().casefold()
        matches = self.rows if sort == "oldest" else reversed(self.rows)
        # Literal substring search also works for Chinese and punctuation in IDs.
        found = []
        for row in matches:
            if not needle or any(
                needle in row[k].casefold() for k in ("prompt", "answer")
            ):
                found.append(row)
                if len(found) == 8:
                    break
        return {"success": True, "results": found}


class Archive:
    def __init__(self, services, name):
        if not re.fullmatch("[A-Za-z0-9_-]{1,64}", name):
            raise UserError(
                "Invalid chat name / 对话名只允许 1–64 个字母、数字、_ 或 -"
            )
        self.root = Path(services.data_dir) / "protected-v1"
        # Prefix avoids special filenames. Hex keeps case-sensitive chat names on macOS.
        self.path = self.root / ("chat-" + name.encode().hex() + ".sqlite")
        self.policy = services.policy
        with self.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS turns (
                    id TEXT PRIMARY KEY, parent TEXT REFERENCES turns(id),
                    prompt TEXT NOT NULL, answer TEXT NOT NULL, stamp TEXT NOT NULL,
                    snapshot TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS tips (name TEXT PRIMARY KEY, tip TEXT REFERENCES turns(id));
                CREATE TABLE IF NOT EXISTS selection (
                    id INTEGER PRIMARY KEY CHECK(id=1), current TEXT, previous TEXT, rev INTEGER
                );
                INSERT OR IGNORE INTO tips VALUES ('main',NULL);
                INSERT OR IGNORE INTO selection VALUES (1,'main',NULL,0);
            """)

    @contextmanager
    def connection(self, write=False):
        if (
            self.root.is_symlink()
            or self.path.is_symlink()
            or self.policy.check_read(str(self.path)) is not None
            or self.policy.check_write(str(self.path)) is not None
        ):
            raise UserError("Storage unavailable / 当前不允许使用存档")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db

    @staticmethod
    def read(db):
        current, rev, head = db.execute(
            "SELECT current,rev,tip FROM selection JOIN tips ON current=name"
        ).fetchone()
        state = {"memory": [], "user": [], "files": {}}
        if head:
            state = json.loads(
                db.execute("SELECT snapshot FROM turns WHERE id=?", (head,)).fetchone()[
                    0
                ]
            )
        rows = []
        seen = set()
        while head:
            if head in seen:
                raise UserError("Corrupt archive / 存档异常")
            seen.add(head)
            parent, prompt, answer, stamp = db.execute(
                "SELECT parent,prompt,answer,stamp FROM turns WHERE id=?", (head,)
            ).fetchone()
            rows.append(
                {"session_id": head, "prompt": prompt, "answer": answer, "time": stamp}
            )
            head = parent
        return View(rev, current, rows[::-1], state)

    def view(self):
        with self.connection() as db:
            return self.read(db)

    def finish(self, view, prompt, answer, peek):
        with self.connection(write=not peek) as db:
            current, rev, parent = db.execute(
                "SELECT current,rev,tip FROM selection JOIN tips ON current=name"
            ).fetchone()
            if (current, rev) != (view.branch, view.rev):
                raise UserError(
                    "Attempt changed. Reply discarded. / 已切换尝试，本次回复已丢弃。"
                )
            if peek:
                return None
            stamp = datetime.now().astimezone().isoformat(timespec="seconds")
            node = uuid.uuid4().hex
            db.execute(
                "INSERT INTO turns VALUES (?,?,?,?,?,?)",
                (node, parent, prompt, answer, stamp, encode(view.state)),
            )
            db.execute("UPDATE tips SET tip=? WHERE name=?", (node, current))
            db.execute("UPDATE selection SET rev=rev+1")
            return node

    def branches(self):
        with self.connection() as db:
            rows = db.execute("""SELECT name, name=current, stamp, prompt
                FROM selection CROSS JOIN tips LEFT JOIN turns ON tip=turns.id ORDER BY tips.rowid""")
            return list(rows)

    def move(self, op, arg):
        with self.connection(write=True) as db:
            view = self.read(db)
            tips = dict(db.execute("SELECT name,tip FROM tips"))
            current = view.branch
            if op == "fork":
                if not re.fullmatch("[1-9][0-9]{0,8}", arg) or int(arg) > len(
                    view.rows
                ):
                    raise UserError("Select a turn from /slip list / 请选择有效轮次")
                target = f"try-{len(tips)}"
                parent = view.rows[int(arg) - 2]["session_id"] if int(arg) > 1 else None
                db.execute("INSERT INTO tips VALUES (?,?)", (target, parent))
            elif op == "adopt" and not arg and current != "main":
                target = "main"
                db.executemany(
                    "UPDATE tips SET tip=? WHERE name=?",
                    [(tips[current], "main"), (tips["main"], current)],
                )
            elif op == "back" and not arg:
                target = db.execute("SELECT previous FROM selection").fetchone()[0]
            elif op == "switch":
                target = arg
            else:
                raise UserError("See /slip help / 请查看 /slip help")
            if (
                not target
                or not db.execute(
                    "SELECT 1 FROM tips WHERE name=?", (target,)
                ).fetchone()
            ):
                raise UserError(
                    "Select an attempt from /slip branches / 请选择有效尝试"
                )
            if current != target:
                db.execute(
                    "UPDATE selection SET previous=current,current=?,rev=rev+1",
                    (target,),
                )
            return target
