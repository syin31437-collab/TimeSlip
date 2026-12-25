"""Build from an explicit allowlist. The output contains no user or test state."""

import io
import json
import re
import zipfile
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "plugin"
DELIVERY = ROOT.parents[1] / "dist"
NAME = "TimeSlip-2.1.3.zip"


def build():
    meta = json.loads((SRC / "plugin.json").read_text())
    assert meta["version"] == "2.1.3"
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for name in (
            "plugin.json",
            "main.py",
            "history.py",
            "engine.py",
            "permissions.py",
            "relay.py",
            "toolbox.py",
            "sandbox.py",
            "web.py",
            "index.js",
            "README.md",
        ):
            data = (SRC / name).read_bytes()
            assert all(
                t not in data
                for t in (
                    b"/Users/",
                    b"Authorization: Bearer",
                    b'"api_key":',
                    b"localhost:",
                    b"127.0.0.1",
                    b"TMDEBUG",
                    b"timeslip-native",
                )
            )
            if re.search(
                rb"(?:sk-[A-Za-z0-9_-]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)",
                data,
            ):
                raise ValueError("Possible credential in " + name)
            e = zipfile.ZipInfo(name, date_time=(2026, 12, 23, 0, 0, 0))
            e.external_attr = 0o100644 << 16
            z.writestr(e, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return stream.getvalue()


if __name__ == "__main__":
    raw = build()
    DELIVERY.mkdir(exist_ok=True)
    (DELIVERY / NAME).write_bytes(raw)
    (DELIVERY / (NAME + ".sha256")).write_text(
        sha256(raw).hexdigest() + "  " + NAME + "\n"
    )
    print(str(DELIVERY), len(raw), sha256(raw).hexdigest())
