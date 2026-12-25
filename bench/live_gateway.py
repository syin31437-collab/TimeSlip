"""One short-lived audit sink. No raw model traffic or credentials on disk."""

import hashlib
import http.client
import json
import re
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = "deepseek-flash"
REVIEW = "Review the conversation above and consider saving to memory"


def events(raw):
    if raw.lstrip().startswith(b"{"):
        yield json.loads(raw)
        return
    for line in raw.splitlines():
        if line.startswith(b"data:") and line[5:].strip() != b"[DONE]":
            yield json.loads(line[5:])


def counts(data):
    inp = out = 0
    for event in events(data):
        u = event.get("usage") or event.get("message", {}).get("usage") or {}
        inp = max(inp, u.get("prompt_tokens", u.get("input_tokens", 0)))
        out = max(out, u.get("completion_tokens", u.get("output_tokens", 0)))
    return inp, out


@contextmanager
def capture(key, nonce):
    traces = []
    errors = []
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            if self.path not in ("/v1/messages", "/v1/chat/completions"):
                self.send_error(404)
                return
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= 300000:
                self.send_error(400)
                return
            body = json.loads(self.rfile.read(n))
            text = json.dumps(body, ensure_ascii=False)
            if nonce not in text or re.search(
                r"/Users/|sk-[\w-]{18,}|ghp_[a-zA-Z0-9]{20,}|@gmail[.]com", text
            ):
                errors.append("unexpected or non-fixture request")
                self.send_error(403)
                return
            messages = self.path.endswith("/messages")
            headers = {
                "Content-Type": "application/json",
                "Authorization": "Bearer " + key,
            }
            if messages:
                headers["anthropic-version"] = "2023-06-01"
            body.update(model=MODEL, thinking={"type": "disabled"}, max_tokens=1400)
            body.pop("think", None)
            data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
            with lock:
                if len(traces) >= 24 or errors:
                    self.send_error(429)
                    return
                trace = {"body": body, "sha256": hashlib.sha256(data).hexdigest()}
                traces.append(trace)
            conn = http.client.HTTPSConnection("api.deepseek.com", timeout=65)
            try:
                conn.request(
                    "POST",
                    ("/anthropic" if messages else "") + self.path,
                    body=data,
                    headers=headers,
                )
                result = conn.getresponse()
                response = result.read()
                if result.status != 200:
                    errors.append("DeepSeek HTTP " + str(result.status))
                    self.send_error(502)
                    return
                trace["usage"] = counts(response)
                print(
                    "HTTP",
                    len(traces),
                    result.status,
                    trace["usage"],
                    "review" if REVIEW in text else "turn",
                    flush=True,
                )
                self.send_response(200)
                self.send_header("Content-Type", result.getheader("Content-Type"))
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)
            except Exception as e:  # noqa: BLE001 - redact errors at the HTTP boundary
                errors.append(type(e).__name__)
                self.send_error(502)
            finally:
                conn.close()

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/v1", traces
        finally:
            server.shutdown()
            thread.join()
            if errors:
                raise RuntimeError(str(errors[:3]))
