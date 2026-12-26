"""Launch 3 parallel freecadcmd workers to route ATX24, EPS8 and GPU PCIe branches."""
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SPEC_DIR = Path(__file__).resolve().parent
BRANCHES = ["ATX24", "EPS8", "GPU_PCIe"]
CACHE = Path(os.environ.get("TEMP", "C:/Users/pqcmm/AppData/Local/Temp")) / "itx200_cable_branch_cache"
RUNNER = r"C:/Users/pqcmm/AppData/Local/Temp/itx200_headless/run_fc_func.py"
FC_CMD = r"D:/Software/FreeCAD 26.3/bin/freecadcmd.exe"


def launch_one(branch, extra_blockers=""):
    b_idx = BRANCHES.index(branch)
    env = dict(os.environ)
    env["MOD_DIR"] = str(SPEC_DIR)
    env["MOD_NAME"] = "cable_parallel_ext"
    env["FUNC_NAME"] = "run_one_branch"
    env["BRANCH_IDX"] = str(b_idx)
    env["EXTRA_BLOCKER_BRANCHES"] = extra_blockers
    out_log = open(CACHE / f"{branch}_stdout.log", "w", encoding="utf-8")
    p = subprocess.Popen([FC_CMD, RUNNER], env=env, stdout=out_log, stderr=subprocess.STDOUT)
    return p, out_log


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    for br in BRANCHES:
        p = CACHE / f"{br}_branch.FCStd"
        if p.exists():
            p.unlink()

    procs = {}
    for br in BRANCHES:
        p, f = launch_one(br)
        procs[br] = (p, f)
        print(f"Launched {br} pid={p.pid}", flush=True)

    t0 = time.time()
    done = set()
    while len(done) < 3 and time.time() - t0 < 600:
        for br in BRANCHES:
            if br in done:
                continue
            p, f = procs[br]
            if (CACHE / f"{br}_branch.FCStd").exists() or p.poll() is not None:
                done.add(br)
                f.close()
                rc = p.poll()
                blog = CACHE / f"{br}.log"
                tail = blog.read_text(encoding="utf-8")[-1200:] if blog.exists() else ""
                print(f"[{time.time()-t0:.0f}s] {br} finished rc={rc}\n{tail}", flush=True)
        time.sleep(2)

    for br, (p, f) in procs.items():
        if p.poll() is None:
            print(f"{br} still running at timeout -> kill", flush=True)
            p.kill()
        try:
            f.close()
        except Exception:
            pass

    ok = all((CACHE / f"{br}_branch.FCStd").exists() for br in BRANCHES)
    print("All branch cache files present?", ok, flush=True)
    if not ok:
        sys.exit(2)

    # Merge branches
    env = dict(os.environ)
    env["MOD_DIR"] = str(SPEC_DIR)
    env["MOD_NAME"] = "cable_parallel_ext"
    env["FUNC_NAME"] = "merge_branches"
    r = subprocess.run([FC_CMD, RUNNER], env=env, capture_output=True, text=True, timeout=120)
    for l in r.stdout.splitlines():
        if "MERGED CABLES" in l or "Error" in l:
            print(l[:1500], flush=True)
    if r.returncode != 0:
        print("merge stderr:", r.stderr[-1500:], flush=True)
        sys.exit(3)
    print("CABLES PARALLEL PIPELINE DONE", flush=True)


if __name__ == "__main__":
    main()
