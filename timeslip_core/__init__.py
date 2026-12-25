"""A single-writer reference adapter. Keep checkpoints private, send only context()."""

import json
from copy import deepcopy
from dataclasses import dataclass
from threading import RLock

from . import history as h
from .history import Refused

__all__ = ["Context", "Refused", "Timeline"]


@dataclass(frozen=True)
class Context:
    revision: str
    messages: list[dict[str, str]]
    memory: dict[str, str]
    files: dict[str, str]


class Timeline:
    """One protected conversation. A revision guards every write against stale work."""

    def __init__(self):
        self._lock = RLock()
        self._state = h.new()
        self._state["on"] = True
        h.serialize(self._state)

    def context(self) -> Context:
        with self._lock:
            rows = h.path(self._state)
            messages = []
            for row in rows:
                messages.extend(
                    [
                        {"role": "user", "content": row["q"]},
                        {"role": "assistant", "content": row["a"]},
                    ]
                )
            return Context(
                self._state["rev"],
                messages,
                dict(rows[-1]["memory"]) if rows else {},
                h.files_of(rows),
            )

    def attempts(self):
        """For the human UI only. Includes text from inactive attempts."""
        with self._lock:
            view = h.view(self._state)
            return view["current"], view["branches"]

    def commit(
        self, revision: str, question: str, answer: str, *, files=None, memory=None
    ):
        """Commit a successful turn. Deltas use None to delete a key. Return a turn ID."""
        with self._lock:
            state = self._editable(revision)
            prior = self.context()
            h.require(
                isinstance(question, str)
                and question.strip()
                and len(question) <= h.MAX_QUESTION,
                "Expected a nonempty question",
            )
            h.require(isinstance(answer, str), "Expected a text answer")
            changes = dict(files or {})
            for name, value in changes.items():
                h.check_name(name)
                if value is None:
                    prior.files.pop(name, None)
                else:
                    h.write(prior.files, name, value)
            for key, value in (memory or {}).items():
                h.require(
                    isinstance(key, str) and 0 < len(key) <= 80, "Invalid memory key"
                )
                if value is None:
                    prior.memory.pop(key, None)
                else:
                    h.require(
                        isinstance(value, str) and len(value) <= 2048,
                        "Invalid memory value",
                    )
                    prior.memory[key] = value
            h.require(len(prior.memory) <= 64, "Too many notes")
            h.add(state, question, answer, changes, prior.memory)
            h.serialize(state)
            self._state = state
            return state["branches"][state["current"]]["tip"]

    def _editable(self, revision):
        h.require(
            revision == self._state["rev"], "Stale result. The active path changed."
        )
        return deepcopy(self._state)

    def change(self, revision: str, operation: str, target: str = "") -> str:
        """fork/slip target a turn before it was sent. switch/remove target an attempt."""
        with self._lock:
            h.require(
                operation in {"fork", "slip", "undo", "switch", "adopt", "remove"},
                "Unsupported operation",
            )
            state = self._editable(revision)
            h.change(state, operation, target)
            h.serialize(state)
            self._state = state
            return state["current"]

    def dump(self) -> bytes:
        """Private state, including old branches. Never put this in the model prompt."""
        with self._lock:
            return json.dumps(
                self._state, ensure_ascii=False, separators=(",", ":")
            ).encode()

    @classmethod
    def restore(cls, data: bytes):
        """Restore trusted local output of dump() and invalidate in-flight results."""
        h.require(
            isinstance(data, bytes) and len(data) <= h.MAX_SIZE, "Invalid checkpoint"
        )
        state = json.loads(data)
        h.require(
            state.get("format") == 2 and state.get("on") is True,
            "Incompatible checkpoint",
        )
        h.path(state)
        h.serialize(state)
        obj = cls()
        obj._state = state
        return obj
