"""Page capabilities are ephemeral. Nothing is serialized into a chat or fork."""

import secrets
import time
from dataclasses import dataclass

from .history import require


@dataclass
class Access:
    ticket: str
    revision: str
    deadline: float
    page: bool
    device: bool


class Grants:
    def __init__(self):
        self.live = {}

    def issue(self, path, revision, scope, device=False):
        require(scope in ("once", "page"), "请选择授权范围。")
        now = time.monotonic()
        for key, item in list(self.live.items()):
            if item.deadline <= now:
                del self.live[key]
        page = scope == "page"
        ttl = 8 * 3600 if page else 600
        item = Access(secrets.token_hex(24), revision, now + ttl, page, device is True)
        self.live[path] = item
        return {
            "ticket": item.ticket,
            "scope": scope,
            "ttl": ttl,
            "device": item.device,
        }

    def valid(self, path, ticket, revision):
        grant = self.live.get(path)
        return bool(
            grant
            and ticket == grant.ticket
            and revision == grant.revision
            and time.monotonic() < grant.deadline
        )

    def use(self, path, ticket, revision):
        if not ticket:
            return None
        require(
            self.valid(path, ticket, revision), "工具授权已失效，请刷新后重新选择。"
        )
        grant = self.live[path]
        if not grant.page:
            del self.live[path]
        return grant

    def advance(self, path, grant, revision):
        # Only a completed send with this precise grant may carry it forward.
        # Rewinds, sync, failed turns, adoption or another tab cannot do so.
        if grant is not None and self.live.get(path) is grant:
            grant.revision = revision

    def revoke(self, path, ticket):
        current = self.live.get(path)
        if current and current.ticket == ticket:
            del self.live[path]
