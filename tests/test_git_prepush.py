#!/usr/bin/env python3
"""git の関所 pre-push の約束：.fox/check.sh が落ちたら push を止め、通れば通す。
timeout コマンドが無い素の Mac でも動く（PATH から外して確かめる）。"""
import os, pathlib, subprocess, sys, tempfile

HOOK = pathlib.Path(__file__).resolve().parent.parent / "tools" / "fox-git-guard" / "pre-push"
ZERO = "0" * 40


def run(check_body, extra_env=None):
    with tempfile.TemporaryDirectory() as d:
        clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}  # hook の中で呼ばれても別リポを触らない
        subprocess.run(["git", "init", "-q", d], check=True, env=clean)
        if check_body is not None:
            f = pathlib.Path(d, ".fox", "check.sh"); f.parent.mkdir()
            f.write_text("#!/bin/sh\n" + check_body + "\n"); f.chmod(0o755)
        env = {"PATH": "/usr/bin:/bin", "HOME": d, "FOX_NO_QUEUE": "1", **(extra_env or {})}
        return subprocess.run([str(HOOK)], cwd=d, env=env, input=f"x x {ZERO} {ZERO}\n",
                              capture_output=True, text=True, timeout=30).returncode


bad = []
if run("exit 1") == 0: bad.append("落ちるテストで push が止まらない")
if run("exit 0") != 0: bad.append("通るテストで push が止まる")
if run(None) != 0: bad.append(".fox/check.sh が無いリポで push が止まる")
if run("exit 1", {"FOX_SKIP_CHECK": "1"}) != 0: bad.append("FOX_SKIP_CHECK=1 が効かない")
print("\n".join(bad) or "ok: pre-push 4 件")
sys.exit(1 if bad else 0)
