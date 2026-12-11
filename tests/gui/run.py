"""GUI event-simulation tests.

    python tests/gui/run.py [-k PATTERN] [--no-build] [--shots DIR] [--ui-scale 0.8] [--blender PATH | VERSION]
    python tests/gui/run.py -k PATTERN --blenders 5.2,5.3   # the same files on each supported Blender

Builds and installs the extension into the same sandbox as tests/run.py,
then runs each tests/gui/gui_*.py in a GUI Blender started with
``--factory-startup --enable-event-simulate`` (real mouse/keyboard input is
ignored, a window appears briefly). Only the Blender process started here is
terminated on timeout. Prints PASS/FAIL per check; exit 1 on any failure.
``--ui-scale`` sets Preferences > Interface > Resolution Scale for every test (also after
a template switch, which reloads factory preferences); 0.8 = the Maya density preset on a
125 % display.
``--blender 5.3`` is the newest portable 5.3 build (tools/build.py ``blender_exe``: a version like 5.3.0, a minor
like 5.3, or a path); the default is 5.2 LTS.
``--blenders``: one run per Blender (portable builds in ``%LOCALAPPDATA%/allset_blenders/blender-<ver>-windows-x64``,
or paths), one after the other, each in its own sandbox ``<ALLSET_SANDBOX or test_env>_<ver>``; the extension is
built once.
``--resume``: after an interrupted run, run it again with the same options plus ``--resume``: files that already
have a result from the same zip and Blender are reported from that result, only the rest start a Blender.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))
import run as headless  # noqa: E402

blender_exe = headless.build.blender_exe      # a version / minor -> its portable build; a path stays


def run_matrix(args):
    """Run this runner once per Blender in ``args.blenders``, one after the other (one Blender at a time)."""
    if not args.no_build:
        headless.build.main(["--blender", args.blender, "--no-legacy"])
    base = os.environ.get("ALLSET_SANDBOX", "test_env")
    summary, worst = [], 0
    for n, ver in enumerate(v.strip() for v in args.blenders.split(",") if v.strip()):
        try:
            exe = blender_exe(ver)
        except SystemExit as missing:      # no portable build of that minor
            exe = str(missing)
        tag = ver if exe != ver else str(n)
        if not Path(exe).exists():
            print(f"MISSING  {ver}: {exe}")
            summary.append((ver, "missing"))
            worst = 1
            continue
        env = dict(os.environ, ALLSET_SANDBOX=f"{base}_{tag}")
        cmd = [sys.executable, str(Path(__file__).resolve()), "--no-build", "--blender", exe, "-k", args.k,
               "--dir", args.dir]
        if args.ui_scale:
            cmd += ["--ui-scale", str(args.ui_scale)]
        if args.include_skipped:
            cmd.append("--include-skipped")
        if args.resume:
            cmd.append("--resume")
        print(f"\n=== Blender {ver} (sandbox tmp/{env['ALLSET_SANDBOX']}) ===", flush=True)
        code = subprocess.call(cmd, env=env, stdin=subprocess.DEVNULL)
        summary.append((ver, "ok" if code == 0 else "FAILED"))
        worst = worst or code
    print("\nBlender matrix:")
    for ver, text in summary:
        print(f"  {ver}: {text}")
    return 1 if worst else 0


# per-file limit: a hung Blender is killed and reported as TIMEOUT, the run goes on with the next file
TIMEOUT = int(os.environ.get("ALLSET_GUI_TIMEOUT", "180"))
# where the kit keeps the last place and size of its floating windows (ui/window_places.py)
PLACES = headless.SANDBOX / "extensions" / ".user" / headless.REPO_ID / headless.PKG_ID / "window_places.json"


def file_timeout(path):
    """A test file may ask for more time with a top-level ``GUI_TIMEOUT = <seconds>`` line (long sweeps)."""
    m = re.search(r"^GUI_TIMEOUT\s*=\s*(\d+)", path.read_text(encoding="utf-8"), re.M)
    return max(int(m.group(1)), TIMEOUT) if m else TIMEOUT


def file_geometry(path):
    """A test file may ask for its own window with a top-level ``GUI_GEOMETRY = "x y w h"`` line; else
    ALLSET_GUI_GEOMETRY or 0 0 1600 900."""
    m = re.search(r"^GUI_GEOMETRY\s*=\s*[\"']([\d ]+)[\"']", path.read_text(encoding="utf-8"), re.M)
    return (m.group(1) if m else os.environ.get("ALLSET_GUI_GEOMETRY", "0 0 1600 900")).split()


def skip_reason(path):
    """A quarantined file has a top-level ``GUI_SKIP = "<reason>"`` line: it hangs or fails only for
    environment reasons; it is left out unless --include-skipped and its checks are done by hand."""
    m = re.search(r"^GUI_SKIP\s*=\s*[\"'](.+)[\"']", path.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else ""


def file_args(path):
    """Extra Blender arguments of one file: a top-level ``GUI_ARGS = "<args>"`` line (e.g. ``--gpu-backend vulkan``
    runs the file's checks on another GPU backend)."""
    m = re.search(r"^GUI_ARGS\s*=\s*[\"'](.+)[\"']", path.read_text(encoding="utf-8"), re.M)
    return m.group(1).split() if m else []


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run Maya Workflow Kit GUI event tests")
    ap.add_argument("-k", default="", help="only files whose name contains this (comma-separated: any)")
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--shots", default="", help="directory for screenshots")
    ap.add_argument("--ui-scale", type=float, default=0.0, help="view.ui_scale for all tests")
    ap.add_argument("--dir", default=str(HERE), help="folder of gui_*.py files (audit repro scripts: tests/gui/audit128)")
    ap.add_argument("--blender", default=os.environ.get("BLENDER", headless.build.DEFAULT_BLENDER),
                    help="blender.exe, or a version / minor of a portable build (5.3 = the newest 5.3)")
    ap.add_argument("--include-skipped", action="store_true", help="also run files marked GUI_SKIP")
    ap.add_argument("--blenders", default="", help="comma-separated Blenders (versions or paths, e.g. 5.2,5.3): "
                                                   "run the selected files on each, one after the other")
    ap.add_argument("--resume", action="store_true",
                    help="keep the results an interrupted run left with the same zip and Blender; run only the rest")
    headless.add_order_args(ap)
    args = ap.parse_args(argv)
    if args.blenders:
        return run_matrix(args)
    args.blender = blender_exe(args.blender)

    if args.zip:
        zip_path = Path(args.zip).resolve()
    elif args.no_build:
        zip_path = headless.build.ext_zip()
    else:
        zip_path = headless.build.main(["--blender", args.blender, "--no-legacy"])
    res_dir = headless.SANDBOX / "results"
    stamp = headless.SANDBOX / "run_stamp.txt"       # which zip and Blender the results in res_dir come from
    run_id = f"{hashlib.sha256(zip_path.read_bytes()).hexdigest()} {Path(args.blender).resolve()}"
    kept = {}
    if args.resume and stamp.exists() and stamp.read_text(encoding="utf-8") == run_id and res_dir.is_dir():
        for p in res_dir.glob("gui_*.json"):
            try:
                kept[p.stem] = json.loads(p.read_text(encoding="utf-8"))
            except ValueError:          # cut off while being written: that file runs again
                pass
    elif args.resume:
        print("--resume: no results from this zip and Blender in the sandbox, every file runs")
    env = headless.make_sandbox()
    res_dir.mkdir(parents=True, exist_ok=True)
    stamp.write_text(run_id, encoding="utf-8")
    for stem, results in kept.items():
        (res_dir / f"{stem}.json").write_text(json.dumps(results), encoding="utf-8")
    env["ALLSET_NO_WELCOME"] = "1"   # the first-start dialog would eat the simulated events
    headless.install(args.blender, zip_path, env)
    if args.ui_scale:
        env["ALLSET_GUI_UI_SCALE"] = str(args.ui_scale)
    if args.shots:
        Path(args.shots).mkdir(parents=True, exist_ok=True)
        env["ALLSET_GUI_SHOTS"] = str(Path(args.shots).resolve())

    env["PYTHONUNBUFFERED"] = "1"     # a Blender killed on timeout keeps what it printed
    passed = failed = skipped = timeouts = 0
    files = headless.order(sorted(p for p in Path(args.dir).resolve().glob("gui_*.py")
                                  if any(k in p.name for k in args.k.split(","))), args)
    for path in files:
        reason = skip_reason(path)
        if reason and not args.include_skipped:
            print(f"SKIP  {path.stem}: {reason}")
            skipped += 1
            continue
        out = headless.SANDBOX / "results" / f"{path.stem}.json"
        log = headless.SANDBOX / "logs" / f"{path.stem}.log"
        if path.stem in kept:
            for r in kept[path.stem]:
                print(f"{'PASS' if r['ok'] else 'FAIL'}  {path.stem}::{r['name']}")
                passed += r["ok"]
                failed += not r["ok"]
            print("      (result kept from the interrupted run)")
            continue
        # every file starts with no remembered kit window places, as when it runs alone: a place an earlier file
        # left (a small Graph Editor, a tall Tool Settings window) would change the size its windows open at
        PLACES.unlink(missing_ok=True)
        cmd = [args.blender, "--factory-startup", "--enable-event-simulate", *os.environ.get("ALLSET_GUI_ARGS", "").split(),
               *file_args(path),
               # ALLSET_GUI_GEOMETRY="2048 0 1600 900": open the window on a second monitor
               "--window-geometry", *file_geometry(path),
               "--python", str(path), "--", str(out)]
        with headless.blender_slots.slot(f"gui {path.stem}"), \
                open(log, "w", encoding="utf-8", errors="replace") as fh:
            proc = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL,
                                    stdout=fh, stderr=subprocess.STDOUT)
            timed_out = False
            try:
                proc.wait(timeout=file_timeout(path))
            except subprocess.TimeoutExpired:
                proc.kill()  # only the Blender we started
                timed_out = True
        timeouts += timed_out
        results = json.loads(out.read_text(encoding="utf-8")) if out.exists() else \
            [{"name": f"TIMEOUT after {file_timeout(path)} s" if timed_out else "<no result file>", "ok": False}]
        for r in results:
            print(f"{'PASS' if r['ok'] else 'FAIL'}  {path.stem}::{r['name']}")
            passed += r["ok"]
            failed += not r["ok"]
        print(f"      (log: {log.relative_to(ROOT)})")

    print(f"\n{passed} passed, {failed} failed, {len(files)} file(s)"
          + (f", {timeouts} timed out" if timeouts else "") + (f", {skipped} skipped (GUI_SKIP)" if skipped else ""))
    return 1 if failed or not files else 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import hidden_desktop  # noqa: E402  (test Blenders never show on screen)
    hidden_desktop.ensure_hidden()
    sys.exit(main())
