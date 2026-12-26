"""Build obstacle index once, then run 3 parallel fast cable workers and merge."""
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SPEC_DIR = Path(__file__).resolve().parent
FC_CMD = r"D:/Software/FreeCAD 26.3/bin/freecadcmd.exe"
RUNNER = r"C:/Users/pqcmm/AppData/Local/Temp/itx200_headless/run_fc_func.py"
CACHE = Path("C:/Users/pqcmm/AppData/Local/Temp/itx200_cable_fast_cache")
BRANCHES = ["ATX24", "EPS8", "GPU_PCIe"]


def call_fc(mod_name, func_name, extra_env=None, timeout=300):
    env = dict(os.environ)
    env["MOD_DIR"] = str(SPEC_DIR)
    env["MOD_NAME"] = mod_name
    env["FUNC_NAME"] = func_name
    if extra_env:
        env.update(extra_env)
    r = subprocess.run([FC_CMD, RUNNER], env=env, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    print("Building obstacle slab index...", flush=True)
    rc, out, err = call_fc("fast_occ", "build_index_cache", timeout=300)
    print(f"Index build rc={rc} t done", flush=True)
    if rc != 0:
        print(err[-1500:], out[-1500:])
        sys.exit(2)

    for br in BRANCHES:
        (CACHE / f"{br}_branch.FCStd").unlink(missing_ok=True)
        (CACHE / f"{br}.log").unlink(missing_ok=True)

    def launch_set(blocker_map=None):
        procs = {}
        for i, br in enumerate(BRANCHES):
            extra_env = {"BRANCH_IDX": str(i)}
            if blocker_map and br in blocker_map:
                extra_env["EXTRA_BLOCKER_BRANCHES"] = blocker_map[br]
            env = dict(os.environ)
            env["MOD_DIR"] = str(SPEC_DIR)
            env["MOD_NAME"] = "fast_cable_worker"
            env["FUNC_NAME"] = "run_one_branch"
            env.update(extra_env)
            f = open(CACHE / f"{br}_stdout.log", "w", encoding="utf-8")
            procs[br] = (subprocess.Popen([FC_CMD, RUNNER], env=env, stdout=f, stderr=subprocess.STDOUT), f)
        return procs

    def wait_procs(procs, max_s=420):
        t0 = time.time()
        while time.time() - t0 < max_s:
            all_done = True
            for br, (p, f) in procs.items():
                if p.poll() is None:
                    all_done = False
            if all_done:
                break
            time.sleep(2)
            # print live progress every 20s
            if int(time.time() - t0) % 20 < 2:
                logs = {}
                for br in BRANCHES:
                    lp = CACHE / f"{br}.log"
                    if lp.exists():
                        lines = lp.read_text(encoding="utf-8").strip().splitlines()
                        logs[br] = lines[-1] if lines else ""
                print(f"[{time.time()-t0:.0f}s] {logs}", flush=True)
        for br, (p, f) in procs.items():
            if p.poll() is None:
                p.kill()
                print(f"{br} killed after {max_s}s timeout", flush=True)
            try:
                f.close()
            except Exception:
                pass
        return {br: (CACHE / f"{br}_branch.FCStd").exists() for br in BRANCHES}

    ok_map = wait_procs(launch_set(), max_s=300)
    print("Pass 1 done:", ok_map, flush=True)
    for br in BRANCHES:
        lp = CACHE / f"{br}.log"
        if lp.exists():
            print(f"--- {br} log tail ---\n" + lp.read_text(encoding="utf-8")[-1500:], flush=True)

    if not all(ok_map.values()):
        sys.exit(3)

    # Merge and check cross-branch overlaps; reroute offenders if any
    rc, out, err = call_fc("fast_cable_worker", "merge_fast_branches", timeout=180)
    print("merge rc=", rc, flush=True)
    for l in out.splitlines():
        if "FAST MERGE RESULT" in l:
            print(l, flush=True)
    rep_path = S_REPORT = Path(r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/references/normal_assembly/cable_routing_report.json")
    if rc != 0:
        print(err[-1500:], flush=True)
        sys.exit(4)

    import json
    rep = json.loads(rep_path.read_text(encoding="utf-8"))
    # Reroute conflicting branches avoiding already verified branch if cross overlaps exist
    for _ in range(3):
        ch = rep.get("cross_branch_overlaps", [])
        if not ch:
            break
        # pick branches involved and reroute later-priority ones
        branch_order = ["ATX24", "EPS8", "GPU_PCIe"]
        involved = sorted({c["b_branch"] for c in ch} or {ch[0]["a_branch"]}, key=lambda x: branch_order.index(x) if x in branch_order else 0)
        to_reroute = involved[0] if involved else ch[0]["b_branch"]
        blockers = sorted({c["a_branch"] if c["b_branch"] == to_reroute else c["b_branch"] for c in ch if to_reroute in (c["a_branch"], c["b_branch"])})
        print(f"Cross-branch overlaps found -> rerouting {to_reroute} avoiding {blockers}", flush=True)
        (CACHE / f"{to_reroute}_branch.FCStd").unlink(missing_ok=True)
        rc2, _, err2 = call_fc("fast_cable_worker", "run_one_branch", extra_env={"BRANCH_IDX": str(BRANCHES.index(to_reroute)), "EXTRA_BLOCKER_BRANCHES": ",".join(blockers)}, timeout=360)
        if rc2 != 0:
            print(f"Reroute {to_reroute} failed: {err2[-800:]}", flush=True)
            break
        rc, out, err = call_fc("fast_cable_worker", "merge_fast_branches", timeout=180)
        rep = json.loads(rep_path.read_text(encoding="utf-8"))

    print("FINAL CROSS BRANCH OVERLAPS:", rep.get("cross_branch_overlaps"), flush=True)
    print("CABLES FAST PIPELINE COMPLETE", flush=True)


if __name__ == "__main__":
    main()
