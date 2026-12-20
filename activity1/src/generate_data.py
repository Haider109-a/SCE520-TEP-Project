"""
SCE 520 - Activity 1: data generation for TEP fault detection.

Simulator: jkitchin/tennessee-eastman-profbraatz (course Colab simulator),
closed loop (Ricker-type decentralised PI control), pure-Python backend,
1 s integration step, recorded every 3 min (180 steps).

Datasets written to ../data/ :
  normal_train_r{1..3}.csv   48 h normal operation  -> fit models only
  normal_cal_r{1..4}.csv     24 h normal operation  -> alarm-limit calibration only
  normal_test_r{1..3}.csv    48 h normal operation  -> independent false-alarm test
  idv{01..20}_r{1..3}.csv    28 h, fault switched on at t = 4 h (sample 80),
                             3 independent replicates per fault

Every run has its own random seed (see seed_for), so test data are statistically
independent of training / calibration data. The column `fault` is the ground
truth (0 before onset, IDV number after) and is used ONLY for scoring.

Usage
  python src/generate_data.py                 # full data set (resumable)
  python src/generate_data.py --quick         # 1 h smoke test of 2 faults
  python src/generate_data.py --workers 6
"""
import argparse
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

SAMPLE_STEPS = 180            # 180 x 1 s = 3 min sampling
FAULT_RUN_H = 28.0
FAULT_ONSET_H = 4.0
N_REPS = 3
N_FAULTS = 20

XMEAS = [f"XMEAS{i}" for i in range(1, 42)]
XMV = [f"XMV{i}" for i in range(1, 13)]


def seed_for(kind: str, fault: int, rep: int) -> int:
    """Distinct, reproducible seed for every run (odd, as the TEP RNG prefers)."""
    base = {"train": 314_159_265, "cal": 271_828_183, "test": 161_803_399,
            "fault": 141_421_356}[kind]
    return (base + 97_003 * fault + 1_009 * rep) | 1


def job_list(quick=False):
    if quick:
        return [("train", 0, 1, 1.0, None), ("fault", 1, 1, 1.0, 0.5),
                ("fault", 6, 1, 1.0, 0.5)]
    jobs = []
    # long fault runs first (better load balancing), then normal runs
    for f in range(1, N_FAULTS + 1):
        for r in range(1, N_REPS + 1):
            jobs.append(("fault", f, r, FAULT_RUN_H, FAULT_ONSET_H))
    jobs += [("train", 0, r, 48.0, None) for r in (1, 2, 3)]
    jobs += [("test", 0, r, 48.0, None) for r in (1, 2, 3)]
    jobs += [("cal", 0, r, 24.0, None) for r in (1, 2, 3, 4)]
    # put normal runs first so model development can start early
    normal = [j for j in jobs if j[0] != "fault"]
    faults = [j for j in jobs if j[0] == "fault"]
    return normal + faults


def file_name(kind, fault, rep):
    if kind == "fault":
        return f"idv{fault:02d}_r{rep}.csv"
    return f"normal_{kind}_r{rep}.csv"


def run_one(job):
    kind, fault, rep, hours, onset = job
    from tep import TEPSimulator          # import inside worker (Windows spawn)

    out = DATA / file_name(kind, fault, rep)
    seed = seed_for(kind, fault, rep)
    t0 = time.time()
    sim = TEPSimulator(random_seed=seed, backend="python")
    sim.initialize()
    dist = {fault: (onset, 1)} if fault else None
    res = sim.simulate(duration_hours=hours, disturbances=dist,
                       record_interval=SAMPLE_STEPS)
    df = pd.DataFrame(np.hstack([res.measurements, res.manipulated_vars]),
                      columns=XMEAS + XMV)
    df.insert(0, "time_h", np.round(res.time, 5))
    df = df.iloc[1:].reset_index(drop=True)          # drop the t = 0 point
    if fault:
        df.insert(1, "fault", np.where(df["time_h"] > onset + 1e-9, fault, 0))
    else:
        df.insert(1, "fault", 0)
    tmp = out.with_suffix(".tmp")
    df.to_csv(tmp, index=False, float_format="%.6g")
    tmp.replace(out)
    return dict(file=out.name, kind=kind, fault=fault, rep=rep, seed=seed,
                hours=hours, onset_h=onset, samples=len(df),
                shutdown=bool(res.shutdown),
                shutdown_time_h=None if res.shutdown_time is None else round(float(res.shutdown_time), 3),
                wall_s=round(time.time() - t0, 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()

    DATA.mkdir(exist_ok=True)
    meta_path = DATA / ("metadata_quick.json" if a.quick else "metadata.json")
    meta = json.loads(meta_path.read_text())["runs"] if meta_path.exists() else []
    done = {m["file"] for m in meta if (DATA / m["file"]).exists()}
    meta = [m for m in meta if m["file"] in done]
    jobs = [j for j in job_list(a.quick) if file_name(j[0], j[1], j[2]) not in done]
    print(f"{len(jobs)} runs to do ({len(done)} already present), {a.workers} workers",
          flush=True)

    def save():
        info = dict(simulator="jkitchin/tennessee-eastman-profbraatz v2.5, python backend, closed loop",
                    sample_interval_min=3, fault_run_h=FAULT_RUN_H,
                    fault_onset_h=FAULT_ONSET_H,
                    columns=["time_h", "fault"] + XMEAS + XMV,
                    runs=sorted(meta, key=lambda m: (m["kind"], m["fault"], m["rep"])))
        meta_path.write_text(json.dumps(info, indent=2))

    t0 = time.time()
    with Pool(a.workers) as pool:
        for i, m in enumerate(pool.imap_unordered(run_one, jobs), 1):
            meta.append(m)
            save()
            print(f"[{i:3d}/{len(jobs)}] {m['file']:22s} n={m['samples']:4d} "
                  f"shutdown={m['shutdown']} {m['wall_s']:.0f}s "
                  f"(elapsed {(time.time()-t0)/60:.1f} min)", flush=True)
    print(f"finished in {(time.time()-t0)/60:.1f} min", flush=True)


if __name__ == "__main__":
    sys.exit(main())
