"""Install the actual tarball in a clean profile and boot DSH Web twice."""

import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.3.0-rc.4"


def run(scenario, live_url=None):
    binary = shutil.which("dsh")
    if not binary:
        raise RuntimeError("dsh not found. See bench/README.md")
    with tempfile.TemporaryDirectory(prefix="timeslip-bench-") as folder:
        root = Path(folder).resolve()
        work = root / "project"
        work.mkdir()
        env = {
            "HOME": str(root),
            "PATH": os.environ["PATH"],
            "DSH_HOME": str(root / "dsh"),
            "BENCH_DSH_PATH": str(Path(binary).resolve()),
            "DSH_NO_TELEMETRY": "1",
            "NO_PROXY": "localhost,127.0.0.1,::1",
            "npm_config_update_notifier": "false",
        }
        version = subprocess.check_output(
            [binary, "--version"], env=env, cwd=work, text=True
        ).strip()
        if version != VERSION:
            raise RuntimeError(
                f"Expected DSH {VERSION}, found {version}. Use a local install."
            )
        with (root / "boot.log").open("wb") as log:

            def install(args, cwd):
                subprocess.run(
                    args,
                    cwd=cwd,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=True,
                    timeout=120,
                )

            install(
                ["npm", "pack", "--ignore-scripts", "--pack-destination", str(root)],
                ROOT / "integrations/dsh",
            )
            (archive,) = root.glob("dsh-timeslip-*.tgz")
            install([binary, "plugin", "--profile", "web", "add", str(archive)], work)
            patch = root / "driver.yml"
            plugin = ROOT / (
                "bench/dsh-live.mjs" if live_url else "bench/dsh-driver.mjs"
            )
            if live_url:
                env["TS_URL"] = live_url
            patch.write_text(
                "- insert:\n    - id: timeslip-fixture\n      name: "
                + json.dumps(str(plugin))
                + "\n"
            )
            (work / "scenario.json").write_text(json.dumps(scenario))

            def boot():
                out, failure = work / "result.json", work / "failure.txt"
                proc = subprocess.Popen(
                    [binary, "web", "--patch", str(patch), "--no-open", "--port", "0"],
                    env=env,
                    cwd=work,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
                try:
                    deadline = time.monotonic() + (320 if live_url else 65)
                    while not out.exists() and not failure.exists():
                        if proc.poll() is not None or time.monotonic() > deadline:
                            raise RuntimeError(
                                "DSH test host did not settle. Verify Node, pnpm and DSH versions."
                            )
                        time.sleep(0.1)
                    if failure.exists():
                        raise RuntimeError(failure.read_text()[:1200])
                    result = json.loads(out.read_text())
                    out.unlink()
                    return result
                finally:
                    if proc.poll() is None:
                        proc.terminate()
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()

            trace = boot()
            restored = boot()
            trace["extra"]["restart"] = restored == {
                k: trace[k] for k in ("archive", "updated")
            }
            return trace
