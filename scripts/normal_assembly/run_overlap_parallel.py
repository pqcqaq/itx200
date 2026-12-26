"""Run parallel exact cross-component overlap audit on master assembly components.

Usage (local Anaconda Python):
    python run_overlap_parallel.py
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
SPEC_DIR = Path(__file__).resolve().parent
WORK = Path("C:/Users/pqcmm/AppData/Local/Temp/itx200_normal_overlap")
FC_CMD = r"D:/Software/FreeCAD 26.3/bin/freecadcmd.exe"
NW = 4
JOB_TIMEOUT_S = 22.0


def run_fc_func(mod_name, func_name="main", extra_env=None, timeout=180):
    env = dict(os.environ)
    env["MOD_DIR"] = str(SPEC_DIR)
    env["MOD_NAME"] = mod_name
    env["FUNC_NAME"] = func_name
    if extra_env:
        env.update(extra_env)
    r = subprocess.run(
        [FC_CMD, r"C:/Users/pqcmm/AppData/Local/Temp/itx200_headless/run_fc_func.py"],
        env=env, capture_output=True, text=True, timeout=timeout,
    )
    if r.returncode != 0:
        raise RuntimeError(f"{mod_name}.{func_name} failed rc={r.returncode}: {r.stdout[-2000:]}\n{r.stderr[-2000:]}")


def main():
    if WORK.exists():
        import shutil
        shutil.rmtree(WORK)
    (WORK / "res").mkdir(parents=True)

    print("Preparing flat snapshot and candidate jobs...")
    run_fc_func("prepare_overlap_jobs", extra_env={"OV_WORK": str(WORK)}, timeout=240)
    prep = json.loads((WORK / "prep_summary.json").read_text(encoding="utf-8"))
    print("Prep summary:", prep["total_solid_pair_checks"], "solid-pair checks in", prep["total_jobs"], "jobs")

    procs = {}

    def launch(wid):
        env = dict(os.environ)
        env["OV_WORK"] = str(WORK)
        env["WORKER_ID"] = str(wid)
        env["NWORKERS"] = str(NW)
        p = subprocess.Popen([FC_CMD, str(SPEC_DIR / "overlap_worker.py")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        procs[wid] = {"p": p, "job_id": None, "since": time.time(), "started": time.time(), "attempts": {}}

    for w in range(NW):
        launch(w)

    t0 = time.time()
    attempts = {}
    extra_jobs = []
    next_extra_id = 10000000
    extra_written = False
    timed_out_final = []
    last_print = 0

    while True:
        jobs_done = len(list((WORK / "res").glob("job_*.json")))
        now = time.time()
        if now - last_print >= 10:
            print(f"[{now-t0:.0f}s] jobs done: {jobs_done} (+{len(extra_jobs)} extra retry queued, final timeouts: {len(timed_out_final)})", flush=True)
            last_print = now

        # Track active heartbeats
        active_cur_jobs = {}
        for w in range(NW):
            hb_file = WORK / f"hb_{w}.json"
            if hb_file.exists():
                try:
                    h = json.loads(hb_file.read_text(encoding="utf-8"))
                    active_cur_jobs.setdefault(h["job_id"], []).append(w)
                    # update start tracking per job id
                    for st in [procs[w]]:
                        if st["job_id"] != h["job_id"]:
                            st["job_id"] = h["job_id"]
                            st["since"] = now
                except Exception:
                    pass

        # Check each worker for stall (no result and no hb change)
        for w in list(procs.keys()):
            st = procs[w]
            p = st["p"]
            if p.poll() is None:
                jid = st["job_id"]
                # A job is currently being worked if hb state was start
                hb_file = WORK / f"hb_{w}.json"
                is_working = False
                if hb_file.exists():
                    try:
                        hh = json.loads(hb_file.read_text(encoding="utf-8"))
                        if hh.get("state") == "start":
                            is_working = True
                            if hh["job_id"] != st.get("cur_start_id"):
                                st["cur_start_id"] = hh["job_id"]
                                st["cur_start_ts"] = now
                            else:
                                if now - st.get("cur_start_ts", now) > JOB_TIMEOUT_S:
                                    cur_jid = hh["job_id"]
                                    print(f"Worker {w} stalled on job {cur_jid} > {JOB_TIMEOUT_S}s -> kill & decompose retry", flush=True)
                                    try:
                                        p.kill()
                                    except Exception:
                                        pass
                                    attempts[cur_jid] = attempts.get(cur_jid, 0) + 1
                                    # Requeue its items as individual single-pair jobs (or if already single -> mark final timeout)
                                    if attempts[cur_jid] < 2:
                                        jobs_data = json.loads((WORK / "jobs.json").read_text(encoding="utf-8")) if not (WORK / "jobs_cache.json").exists() else json.loads((WORK / "jobs_cache.json").read_text(encoding="utf-8"))
                                        allj = jobs_data + extra_jobs
                                        found = [j for j in allj if j["job_id"] == cur_jid]
                                        items = found[0]["items"] if found else []
                                        for it in items:
                                            extra_jobs.append({"job_id": next_extra_id, "items": [it]})
                                            next_extra_id += 1
                                    else:
                                        timed_out_final.append(cur_jid)
                                    (WORK / "extra_jobs.json").write_text(json.dumps(extra_jobs), encoding="utf-8")
                                    extra_written = True
                                    time.sleep(0.8)
                                    launch(w)
                                    st = procs[w]
                                    st["cur_start_id"] = None
                            break
                    except Exception:
                        pass
            else:
                # Process exited: if there are still unprocessed jobs assigned to it (and not retryable running elsewhere), relaunch
                if now - st["started"] > 5.0 and (WORK / "res").exists():
                    # Check whether all jobs & extra_jobs are resolved; if not, relaunch
                    all_resolved = check_all_resolved(WORK, len(json.loads((WORK / "jobs.json").read_text(encoding="utf-8"))), extra_jobs, timed_out_final)
                    if not all_resolved:
                        launch(w)

        # If extra_jobs exist, ensure running workers will see extra_jobs.json at end of their main loop;
        # if a worker is idle-exited but its extra jobs still pending, relaunch handled above.
        all_resolved = check_all_resolved(WORK, len(json.loads((WORK / "jobs.json").read_text(encoding="utf-8"))), extra_jobs, timed_out_final)
        if all_resolved:
            print("All overlap jobs resolved.")
            break
        if now - t0 > 900:
            print("Global overlap orchestrator timeout reached.")
            break
        time.sleep(1.0)

    for st in procs.values():
        try:
            if st["p"].poll() is None:
                st["p"].kill()
        except Exception:
            pass

    # Aggregate
    comp_meta = json.loads((WORK / "comp_meta.json").read_text(encoding="utf-8"))
    total_comp = {k: set() for k in comp_meta}
    pair_vol = {}
    pair_cnt = {}
    pair_details = {}
    n_sub_total = 0
    for rf in sorted((WORK / "res").glob("job_*.json")):
        d = json.loads(rf.read_text(encoding="utf-8"))
        for s in d["sub"]:
            v = s["v"]
            if v > 1.0:
                n_sub_total += 1
                k = tuple(sorted((s["ka"], s["kb"])))
                pair_vol[k] = pair_vol.get(k, 0.0) + v
                pair_cnt[k] = pair_cnt.get(k, 0) + 1
                fk = (s["ka"], s["kb"], s["fa"], s["fb"], s["la"], s["lb"])
                pair_details[fk] = pair_details.get(fk, 0.0) + v
                total_comp[s["ka"]].add(s["kb"])
                total_comp[s["kb"]].add(s["ka"])

    summary = {
        "total_solid_pair_checks": prep["total_solid_pair_checks"],
        "overlapping_solid_pairs_gt1mm3": n_sub_total,
        "timed_out_uncomputed_jobs": timed_out_final,
        "cross_component_pairs": [],
        "feature_pair_overlaps": [],
    }
    for k in sorted(pair_vol, key=lambda x: -pair_vol[x]):
        summary["cross_component_pairs"].append({"a": k[0], "b": k[1], "n_solid_overlaps": pair_cnt[k], "vol_mm3": round(pair_vol[k], 2), "vol_cm3": round(pair_vol[k] / 1000.0, 4)})
    det_list = []
    for fk, v in sorted(pair_details.items(), key=lambda kv: -kv[1]):
        det_list.append({"a_comp": fk[0], "b_comp": fk[1], "a_obj": fk[2], "b_obj": fk[3], "a_label": fk[4], "b_label": fk[5], "vol_mm3": round(v, 2)})
    summary["feature_pair_overlaps"] = det_list

    out_path = ROOT / "references/normal_assembly/cross_component_overlap_audit.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nRESULT: {len(summary['cross_component_pairs'])} component pairs with overlaps >1mm3; timed_out={len(timed_out_final)}")
    for p in summary["cross_component_pairs"]:
        print(f"  {p['a']:24s} x {p['b']:24s} n={p['n_solid_overlaps']:4d}  {p['vol_cm3']:10.4f} cm3 ({p['vol_mm3']} mm3)")
    print("Top feature overlaps:")
    for d in summary["feature_pair_overlaps"][:25]:
        print(f"  {d['vol_mm3']:10.2f} mm3 | {d['a_comp']}.{d['a_label'][:18]} x {d['b_comp']}.{d['b_label'][:18]}")
    return summary


def check_all_resolved(work: Path, n_main_jobs: int, extra_jobs, timed_out_final):
    done_ids = set()
    for p in (work / "res").glob("job_*.json"):
        try:
            done_ids.add(int(p.stem.split("_")[1]))
        except Exception:
            pass
    for jid in range(n_main_jobs):
        if jid not in done_ids:
            return False
    for ej in extra_jobs:
        if ej["job_id"] not in done_ids:
            return False
    return True


if __name__ == "__main__":
    main()
