"""Run exactly one native Hermes turn or search in a disposable HOME."""

import json
import os
import sqlite3
import sys
import threading
import traceback
from pathlib import Path

SCHEMA = {
    "name": "timeslip",
    "description": "Branch-local text files. Use write with key and value, read or remove with key, list for names. Use state for a read-only view of memory and user preferences. Never add a note to read memory.",
    "parameters": {
        "type": "object",
        "required": ["op"],
        "properties": {
            "op": {
                "type": "string",
                "enum": ["write", "read", "list", "remove", "state"],
            },
            "key": {"type": "string"},
            "value": {"type": "string"},
        },
    },
}
LOCK = threading.Lock()


def manage(args, *, readonly=False, **kw):
    path = Path(".hermes/managed.json")
    op = args.get("op")
    key = args.get("key", "")
    if readonly and op not in {"list", "read", "state"}:
        return '{"error":"Read only"}'
    if op == "state":
        folder = path.parent / "memories"
        return json.dumps(
            {
                k: (folder / k).read_text() if (folder / k).is_file() else ""
                for k in ("MEMORY.md", "USER.md")
            }
        )
    with LOCK:
        files = json.loads(path.read_text()) if path.exists() else {}
        if op == "list":
            return json.dumps(list(files))
        if (
            not isinstance(key, str)
            or not key
            or len(key) > 160
            or any(not p or p.startswith(".") for p in key.split("/"))
        ):
            return '{"error":"Invalid name"}'
        if op == "read":
            return json.dumps(
                {"file": files[key]} if key in files else {"error": "Unknown file"}
            )
        if op == "write":
            value = args.get("value")
            if (
                not isinstance(value, str)
                or len(value.encode()) > 131072
                or "\x00" in value
            ):
                return '{"error":"Expected text up to 128 KiB"}'
            files[key] = value
        elif op == "remove":
            files.pop(key, None)
        else:
            return '{"error":"Unknown operation"}'
        data = json.dumps(files, ensure_ascii=False)
        if len(files) > 128 or len(data.encode()) > 4194304:
            return '{"error":"Workspace full"}'
        path.write_text(data)
        return '{"success":true}'


def run(req):
    work = Path.cwd()
    home = work / ".hermes"
    if Path.home() != work or Path(os.environ["HERMES_HOME"]) != home:
        raise RuntimeError("bad workspace")
    sys.path.insert(0, sys.argv[1])
    # Hermes also loads a source-checkout .env by default. The child needs no
    # inherited credentials or project config. Only this process is affected.
    from hermes_cli import env_loader

    env_loader.load_hermes_dotenv = lambda **kw: []
    from hermes_constants import get_default_hermes_root, get_hermes_home

    if (
        get_default_hermes_root().resolve() != home
        or get_hermes_home().resolve() != home
    ):
        raise RuntimeError("unexpected Hermes root")
    from hermes_state import SessionDB

    if req["op"] == "search":
        from tools.session_search_tool import session_search

        db = SessionDB(db_path=home / "state.db")
        try:
            return json.loads(session_search(db=db, **req["search"]))
        finally:
            db.close()

    (home / "config.yaml").write_text(
        json.dumps(
            {
                "memory": {
                    "memory_enabled": True,
                    "user_profile_enabled": True,
                    "nudge_interval": req["interval"],
                    "provider": "",
                },
                "agent": {"parallel_tool_call_guidance": False},
                "compression": {"enabled": False},
                "plugins": {"enabled": []},
                "session_reset": {"mode": "none"},
            }
        )
    )
    from agent.background_review import spawn_background_review_thread
    from run_agent import AIAgent
    from tools.memory_tool import get_memory_dir
    from tools.registry import registry
    from toolsets import create_custom_toolset

    if get_memory_dir().resolve() != home / "memories":
        raise RuntimeError("unexpected memories root")
    readonly = req.get("peek", False)
    enabled = (
        ["session_search", "timeslip"]
        if readonly
        else ["memory", "session_search", "timeslip"]
    )
    if readonly:
        SCHEMA["description"] = (
            "Read-only. state returns saved notes and user preferences. list gives file names, read with key returns a file."
        )
        SCHEMA["parameters"]["properties"]["op"]["enum"] = ["state", "list", "read"]
    registry.register(
        name="timeslip",
        toolset="timeslip",
        schema=SCHEMA,
        handler=lambda args, **kw: manage(args, readonly=readonly),
    )
    create_custom_toolset("timeslip", "Managed files", tools=["timeslip"])

    class Protected(AIAgent):
        reviewed = False
        user_profile_changed = False

        def _spawn_background_review(
            self, messages_snapshot, review_memory=False, review_skills=False
        ):
            # Keep the native nudge trigger and reviewer. Serialize the
            # checkpoint after its writes instead of racing the next turn.
            target, _ = spawn_background_review_thread(
                self,
                messages_snapshot,
                review_memory=review_memory,
                review_skills=False,
            )
            review = threading.Thread(target=target, name="bg-review")
            user_file = home / "memories/USER.md"
            old = user_file.read_bytes() if user_file.exists() else b""
            review.start()
            review.join()
            self.user_profile_changed = (
                user_file.exists() and user_file.read_bytes() != old
            )
            self.reviewed = True

    db = SessionDB(db_path=home / "state.db")
    agent = Protected(
        model=req["model"],
        provider="custom",
        api_mode="chat_completions",
        base_url=req["endpoint"],
        api_key=req["key"],
        session_id=req["node"],
        session_db=db,
        enabled_toolsets=enabled,
        skip_context_files=True,
        quiet_mode=True,
        platform="cli",
        max_iterations=10,
        tool_delay=0,
        max_tokens=1600,
        request_overrides={"extra_body": {"thinking": {"type": "disabled"}}},
        save_trajectories=False,
    )
    agent._skill_nudge_interval = 0
    if readonly:
        agent._memory_nudge_interval = 0
    agent._skip_mcp_refresh = True
    agent.compression_enabled = False
    try:
        if (
            set(agent.valid_tool_names) != set(enabled)
            or not agent._memory_store
            or agent._memory_manager
        ):
            raise RuntimeError("unsupported Hermes tool configuration")
        result = agent.run_conversation(
            user_message=req["prompt"], conversation_history=req["history"]
        )
        if (
            result.get("failed")
            or result.get("interrupted")
            or not result.get("final_response")
        ):
            raise RuntimeError("incomplete turn")
        if (
            not readonly
            and (len(req["history"]) // 2 + 1) % req["interval"] == 0
            and not agent.reviewed
        ):
            raise RuntimeError("memory review did not run")
        if not db.get_messages(req["node"]):
            raise RuntimeError("missing persisted messages")
        return {
            "answer": result["final_response"],
            "review": agent.reviewed,
            "user_profile_changed": agent.user_profile_changed,
            "tool_names": sorted(agent.valid_tool_names),
        }
    finally:
        agent.close()
        db.close()
        # Include any outstanding WAL changes, without ever copying a live DB.
        with (
            sqlite3.connect(home / "state.db") as src,
            sqlite3.connect(home / "closed.db") as dest,
        ):
            src.backup(dest)
        os.replace(home / "closed.db", home / "state.db")


if __name__ == "__main__":
    try:
        result = run(json.load(sys.stdin))
        Path("response.json").write_text(json.dumps(result))
    except Exception as exc:  # noqa: BLE001 - do not expose prompts in worker errors
        frames = traceback.extract_tb(exc.__traceback__)
        Path("error.txt").write_text(
            type(exc).__name__
            + " at "
            + ", ".join(f"{Path(f.filename).name}:{f.lineno}" for f in frames[-3:])
        )
        raise SystemExit(1) from None
