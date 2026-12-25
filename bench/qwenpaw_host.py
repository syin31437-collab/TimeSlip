"""Isolated QwenPaw 2.3.1 server, market ZIP and a scripted HTTP model."""

import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

BOOT = """
import sys
def local(event, args):
    if event == "socket.connect":
        peer = args[1]
        if isinstance(peer, tuple) and peer[0] not in ("127.0.0.1","::1"):
            raise PermissionError("audit host is loopback-only")
    if event == "socket.getaddrinfo" and args[0] not in ("127.0.0.1","localhost","::1",None):
        raise PermissionError("no remote DNS in audit")
sys.addaudithook(local)
from qwenpaw.cli.main import cli
cli(args=["app","--host","127.0.0.1","--port",sys.argv[1]])
"""


def check(value, reason):
    if not value:
        raise AssertionError(reason)


def token():
    return secrets.token_hex(16)


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(
            encoded(
                {
                    "object": "list",
                    "data": [
                        {
                            "id": self.server.model,
                            "object": "model",
                            "owned_by": "local",
                        }
                    ],
                }
            ).encode()
        )

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        body = json.loads(raw)
        lab = self.server.lab
        if body.get("model") != self.server.model or not lab.script:
            lab.unexpected += 1
            self.send_error(400, "No scripted reply")
            return
        choice = lab.script.pop(0)
        lab.wire.append((body, len(raw)))
        info = {
            "id": "chatcmpl-" + token(),
            "created": 12345,
            "model": self.server.model,
        }
        tool = "tool_calls" in choice
        reason = "tool_calls" if tool else "stop"
        self.send_response(200)
        if not body.get("stream"):
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(
                encoded(
                    {
                        **info,
                        "object": "chat.completion",
                        "choices": [
                            {"index": 0, "message": choice, "finish_reason": reason}
                        ],
                    }
                ).encode()
            )
            return
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        if tool:
            choice["tool_calls"][0]["index"] = 0
        for delta in (choice, {}):
            chunk = {
                **info,
                "object": "chat.completion.chunk",
                "choices": [
                    {
                        "index": 0,
                        "delta": delta,
                        "finish_reason": None if delta else reason,
                    }
                ],
            }
            self.wfile.write(("data: " + encoded(chunk) + "\n\n").encode())
        self.wfile.write(b"data: [DONE]\n\n")


def answer(s):
    return {"role": "assistant", "content": s}


def tool(name, **kw):
    return {
        "role": "assistant",
        "tool_calls": [
            {
                "id": "call_" + token(),
                "type": "function",
                "function": {"name": name, "arguments": encoded(kw)},
            }
        ],
    }


class Server:
    def __init__(self, stack, live_url=None):
        self.root = Path(
            stack.enter_context(tempfile.TemporaryDirectory(prefix="ts-store-"))
        ).resolve()
        self.work = self.root / ".qwenpaw"
        self.secret = self.root / ".secret"

        self.http = build_opener(ProxyHandler({}))
        self.script = []
        self.wire = []
        self.unexpected = 0
        self.env = {
            "HOME": str(self.root),
            "PATH": os.environ["PATH"],
            "TMPDIR": str(self.root),
            "QWENPAW_WORKING_DIR": str(self.work),
            "QWENPAW_SECRET_DIR": str(self.secret),
            "QWENPAW_DISABLE_KEYRING": "1",
            "QWENPAW_TELEMETRY_DISABLED": "1",
            "HTTP_PROXY": "http://127.0.0.1:9",
            "HTTPS_PROXY": "http://127.0.0.1:9",
            "NO_PROXY": "localhost,127.0.0.1,::1",
        }
        self.log = stack.enter_context(tempfile.TemporaryFile())  # noqa: SIM115
        self.backends = {}
        for name in ("alpha", "beta"):
            srv = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Endpoint))
            srv.model = "ts-" + name
            srv.lab = self
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            stack.callback(srv.shutdown)
            self.backends[name] = srv
        self.proc = None
        stack.callback(self.stop)
        self.start()
        for name, srv in self.backends.items():
            self.api(
                "/models/custom-providers",
                {
                    "id": name,
                    "name": name,
                    "api_key": "synthetic-local",
                    "chat_model": "OpenAIChatModel",
                    "default_base_url": live_url
                    or f"http://127.0.0.1:{srv.server_port}/v1",
                    "auto_discover": False,
                    "models": [{"id": srv.model, "name": srv.model, "is_free": True}],
                },
            )

    def start(self):
        if not hasattr(self, "port"):
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                self.port = s.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self.api_url = self.url + "/api"
        self.proc = subprocess.Popen(
            [sys.executable, "-B", "-c", BOOT, str(self.port)],
            cwd=self.root,
            env=self.env,
            stdout=self.log,
            stderr=subprocess.STDOUT,
        )
        for _ in range(260):
            check(self.proc.poll() is None, "host died")
            try:
                self.api("/chats")
                return
            except URLError:
                time.sleep(0.2)
        raise TimeoutError("stock host startup timeout")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=12)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()

    def api(self, path, data=None, method=None, cid=None, expect=200):
        headers = {
            "Content-Type": "application/json",
            "X-TimeSlip-Action": "1",
            "X-Agent-Id": "default",
        }
        if cid:
            headers["X-Chat-Id"] = cid
        req = Request(
            self.api_url + path,
            None if data is None else encoded(data).encode(),
            headers=headers,
            method=method,
        )
        try:
            with self.http.open(req, timeout=60) as reply:
                text = reply.read().decode()
                status = reply.status
        except HTTPError as error:
            status = error.code
            text = error.read().decode()
        check(
            status == expect or (expect == 200 and status == 201),
            f"HTTP {path.split('/')[1]} {status}, expected {expect}",
        )
        return text if path == "/console/chat" else json.loads(text)

    def upload(self, raw):
        boundary = token()
        data = (
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="timeslip.zip"\r\nContent-Type: application/zip\r\n\r\n'
            ).encode()
            + raw
            + f"\r\n--{boundary}--\r\n".encode()
        )
        req = Request(
            self.api_url + "/plugins/upload",
            data,
            headers={"Content-Type": "multipart/form-data; boundary=" + boundary},
        )
        try:
            with self.http.open(req, timeout=90) as r:
                return json.load(r)
        except HTTPError as e:
            raise RuntimeError(e.read()[:700])


def scripted(action):
    key = action.get("key")
    if action["op"] == "state":
        return tool("memory_search", query="budget")
    if action["op"] == "remember":
        return tool("remember", key=key, value=action["value"])
    if action["op"] == "read":
        return tool("read_file", path=key)
    if action["op"] == "write":
        return tool("write_file", path=key, content=action["value"])
    raise ValueError(action["op"])


def run(scenario):
    import runpy
    from contextlib import ExitStack

    project = Path(__file__).resolve().parents[1]
    build = runpy.run_path(str(project / "integrations/qwenpaw/build.py"))["build"]
    with ExitStack() as stack:
        server = Server(stack)
        installed = server.upload(build())
        check(installed["loaded"] and installed["status"] == "active", "plugin load")
        cid = server.api(
            "/chats",
            {
                "name": "Bench",
                "session_id": token(),
                "channel": "console",
                "user_id": "default",
            },
        )["id"]
        state, requests = {}, {}

        def act(op, **kw):
            result = server.api(
                "/timeslip/control",
                {"op": op, "chatId": cid, "rev": state.get("rev", ""), **kw},
                cid=cid,
            )
            if op != "read":
                state.update(result)
            return result

        def inspect():
            return {
                "file": act("read", name="plan.txt")["content"],
                "memory": state["memory"]["budget"],
            }

        def turn(phase, provider="alpha"):
            model = {"provider_id": provider, "model_id": "ts-" + provider}
            server.api(
                "/chats/" + cid + "/model",
                {"provider_id": provider, "model": model["model_id"]},
                "PUT",
                cid,
            )
            item = scenario[phase]
            start = len(server.wire)
            server.script = [scripted(i) for i in item["actions"]] + [
                answer(item["answer"])
            ]
            act("turn", q=item["prompt"], receipt=token(), model=model)
            check(
                not server.script and not server.unexpected,
                "unexpected provider traffic",
            )
            check(
                item["answer"] in state["rows"][-1]["a"],
                "Missing reply in the host log",
            )
            requests[phase] = [body for body, _ in server.wire[start:]]

        act("enable")
        turn("a")
        before = inspect()
        turn("b")
        abandoned = inspect()
        act("fork", target=state["rows"][-1]["id"])
        restored = inspect()
        turn("c", "beta")
        updated = inspect()
        server.stop()
        server.start()
        # The chat API starts accepting requests before installed apps are active.
        for _ in range(100):
            if any(
                p["id"] == "timeslip" and p["loaded"] and p["status"] == "active"
                for p in server.api("/plugins")
            ):
                break
            time.sleep(0.2)
        else:
            raise RuntimeError("TimeSlip did not activate on restart")
        act("state")
        resumed = inspect()
        act("switch", target="main")
        archive = inspect()
        return {
            "requests": requests,
            "before": before,
            "abandoned": abandoned,
            "restored": restored,
            "updated": updated,
            "archive": archive,
            "extra": {"restart": resumed == updated},
        }
