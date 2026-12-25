"""Compare Hermes memory boundaries using two temporary homes, never a user profile."""

import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def inspect(home, mode, tag):
    from hermes_constants import get_hermes_home
    from hermes_state import SessionDB
    from tools.memory_tool import MemoryStore, get_memory_dir

    if (
        get_hermes_home().resolve() != home
        or get_memory_dir().resolve() != home / "memories"
    ):
        raise RuntimeError("Refusing to touch a non-test home")
    memory = MemoryStore()
    memory.load_from_disk()
    db = SessionDB(db_path=home / "state.db")
    try:
        if mode == "seed":
            if not memory.add("memory", "Earlier decision PATH" + tag)["success"]:
                raise RuntimeError("Seed write failed")
            db.create_session("earlier", "cli")
            db.append_message("earlier", "user", "PATH" + tag)
        if mode == "write":
            for target, prefix in [("memory", "NOTE"), ("user", "PREF")]:
                if not memory.add(target, prefix + tag)["success"]:
                    raise RuntimeError("Synthetic write failed")
            db.create_session("alternate", "cli")
            db.append_message("alternate", "user", "HISTORY" + tag)
        notes = memory.format_for_system_prompt("memory") or ""
        profile = memory.format_for_system_prompt("user") or ""
        return {
            "prior_note": "PATH" + tag in notes,
            "prior_search": bool(db.search_messages("PATH" + tag)),
            "later_note": "NOTE" + tag in notes,
            "later_preference": "PREF" + tag in profile,
            "later_search": bool(db.search_messages("HISTORY" + tag)),
        }
    finally:
        db.close()


def run(source):
    source = Path(source).resolve(strict=True)
    if not (source / "hermes_state.py").is_file():
        raise ValueError("Expected a trusted Hermes Agent source directory")
    with tempfile.TemporaryDirectory(prefix="timeslip-hermes-") as root:
        work = Path(root).resolve()
        tag = secrets.token_hex(6).upper()
        original, branch = work / "original", work / "branch"
        original.mkdir()

        def step(home, mode):
            env = {
                "HOME": str(work),
                "HERMES_HOME": str(home),
                "PATH": os.environ["PATH"],
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONNOUSERSITE": "1",
            }
            cmd = [
                sys.executable,
                "-I",
                "-B",
                "-c",
                (
                    "import sys,runpy,pathlib; sys.path.insert(0,sys.argv[1]); "
                    "probe=runpy.run_path(sys.argv[2]); "
                    "print(probe['json'].dumps(probe['inspect'](pathlib.Path(sys.argv[3]),"
                    "sys.argv[4],sys.argv[5])))"
                ),
                str(source),
                str(Path(__file__).resolve()),
                str(home),
                mode,
                tag,
            ]
            raw = subprocess.check_output(cmd, env=env, text=True, cwd=work, timeout=45)
            return json.loads(raw.splitlines()[-1])

        step(original, "seed")
        # Only the synthetic, closed test store is copied. No live SQLite files.
        shutil.copytree(original, branch)
        frozen = step(original, "write")
        shared = step(original, "load")
        cut = step(branch, "load")
        report = {
            "same_session": frozen,
            "reloaded_shared_home": shared,
            "pre_change_copy": cut,
        }
        print(json.dumps(report, indent=2))
        expected = {
            "prior_note": True,
            "prior_search": True,
            "later_note": False,
            "later_preference": False,
            "later_search": False,
        }
        if (
            cut != expected
            or frozen != dict(expected, later_search=True)
            or not all(shared.values())
        ):
            raise SystemExit(
                "The observed memory boundary differs from the tested version."
            )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python probe.py PATH_TO_TRUSTED_HERMES_SOURCE")
    run(sys.argv[1])
