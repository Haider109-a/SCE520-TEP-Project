"""
Run the Activity 2 simulation programme on the TEP Python simulator.

Every run starts at the Downs & Vogel base case (Mode 1), lasts 50 h and
applies its disturbance / setpoint change at t = 1 h. This is the same
protocol as Ricker's archived closed-loop runs, so the results can be compared
directly with his data. Samples are logged every 0.05 h (3 min).

Controllers
  ricker   : Ricker (1996) decentralized structure (src/ricker_control.py)
  builtin  : the simulator's own multi-loop controller (temain_mod.f scheme,
             tep.controllers.DecentralizedController), used as a reference

Usage
  python src/simulate.py                 # full programme (resumable)
  python src/simulate.py --only normal   # scenarios whose name contains text
  python src/simulate.py --workers 6
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ricker_control import RickerController, Setpoints, BASE  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DT = 1.0 / 3600.0          # integration step [h]
LOG_EVERY = 180            # 0.05 h
DURATION = 50.0            # h
ONSET = 1.0                # h
SEEDS = [52026101, 52026203, 52026307]   # common random numbers for all scenarios


# ---------------------------------------------------------------------------
# Downs & Vogel (1993) Table 9 operating cost, $/h
# ---------------------------------------------------------------------------
PURGE_COST = np.array([2.206, 6.177, 22.06, 14.56, 17.89, 30.44, 22.94])  # A,C,D,E,F,G,H
PROD_COST = np.array([22.06, 14.56, 17.89])                               # D,E,F


def operating_cost(x: np.ndarray) -> np.ndarray:
    """x: (..., 41) XMEAS array -> $/h (Downs & Vogel Table 9)."""
    x = np.atleast_2d(x)
    purge_comp = x[:, [28, 30, 31, 32, 33, 34, 35]]          # XMEAS 29,31-36
    purge = x[:, 9] * 44.79 * (purge_comp @ PURGE_COST) / 100.0
    prod = 9.21 * x[:, 16] * (x[:, 36:39] @ PROD_COST) / 100.0
    return purge + prod + 0.0536 * x[:, 19] + 0.0318 * x[:, 18]


# ---------------------------------------------------------------------------
# Scenario programme
# ---------------------------------------------------------------------------
G_MW, H_MW = 62.0, 76.0


def pct_g_for_mass_ratio(g_mass_frac: float) -> float:
    """mol% G in stream 11 for a G/H mass split, keeping the base-case
    D+E+F content (G+H = 97.552 mol% at the base case)."""
    g = g_mass_frac / G_MW
    h = (1 - g_mass_frac) / H_MW
    return 100.0 * g / (g + h) * 0.97552


def scenario_list() -> list[dict]:
    sc = []
    # Ricker structure: normal + all 20 IDVs + IDV(12)+(15); 3 seeds, except
    # IDV 18-20 and 12+15 (1 seed, to limit computing time)
    sc.append(dict(name="normal", ctrl="ricker", idv=[]))
    for k in range(1, 21):
        sc.append(dict(name=f"IDV{k:02d}", ctrl="ricker", idv=[k], reps=1 if k >= 18 else 3))
    sc.append(dict(name="IDV12+15", ctrl="ricker", idv=[12, 15], reps=1))
    # Built-in reference controller: normal, D&V recommended set, IDV 6 and 13
    for nm, idv in (("normal", []), ("IDV01", [1]), ("IDV04", [4]), ("IDV06", [6]), ("IDV08", [8]),
                    ("IDV13", [13]), ("IDV12+15", [12, 15])):
        sc.append(dict(name=nm, ctrl="builtin", idv=idv, reps=1))
    # Downs & Vogel Table 7 setpoint changes (Ricker structure only: the
    # built-in controller has no production-rate or pressure setpoint)
    sc.append(dict(name="SP_production-15pct", ctrl="ricker", idv=[], reps=1,
                   sp=dict(production=0.85 * BASE["x17"])))
    sc.append(dict(name="SP_mix_50G-40G", ctrl="ricker", idv=[], reps=1,
                   sp=dict(pct_G=pct_g_for_mass_ratio(0.40))))
    sc.append(dict(name="SP_pressure-60kPa", ctrl="ricker", idv=[], reps=1,
                   sp=dict(pressure=BASE["P"] - 60.0)))
    # Sensitivity: Ricker's later Simulink parameterisation (MultiLoop_mode1)
    for nm, idv in (("IDV01", [1]), ("IDV06", [6])):
        sc.append(dict(name=nm, ctrl="ricker-simulink2002", idv=idv,
                       ctrl_kw=dict(variant="simulink2002"), reps=1))
    out = []
    for s in sc:
        # Ricker structure: 3 seeds; reference controllers: first seed only
        reps = s.pop("reps", 3 if s["ctrl"] == "ricker" else 1)
        for i, seed in enumerate(SEEDS[:reps]):
            d = dict(s, seed=seed, rep=i + 1)
            d["run_id"] = f"{s['ctrl']}__{s['name']}__r{i + 1}"
            out.append(d)
    return out


# ---------------------------------------------------------------------------
# One run
# ---------------------------------------------------------------------------
def make_controller(spec: dict):
    if spec["ctrl"].startswith("ricker"):
        return RickerController(Setpoints(), **spec.get("ctrl_kw", {}))
    from tep.controllers import DecentralizedController
    return DecentralizedController()


def run(spec: dict, duration: float = DURATION, save: bool = True) -> pd.DataFrame:
    from tep.python_backend import PythonTEProcess

    p = PythonTEProcess(spec["seed"])
    p._initialize()
    p.evaluate(0.0, p.yy)
    ctrl = make_controller(spec)
    n = int(round(duration / DT))
    k_on = int(round(ONSET / DT))
    rows, shutdown_t = [], None
    for k in range(n + 1):
        if k == k_on:
            for j in spec["idv"]:
                p.set_idv(j, 1)
            for key, val in spec.get("sp", {}).items():
                setattr(ctrl.sp, key, val)
        xmeas = p.get_xmeas()
        xmv = p.get_xmv()
        if k % LOG_EVERY == 0 or p.is_shutdown():
            row = [k * DT, *xmeas, *xmv]
            if spec["ctrl"].startswith("ricker") and ctrl.log:
                row += list(ctrl.log.values())
            rows.append(row)
        if p.is_shutdown():
            shutdown_t = k * DT
            break
        if k == n:
            break
        new = ctrl.calculate(xmeas, xmv, k)
        for i in range(12):
            p.set_xmv(i + 1, new[i])
        p.step(DT)

    cols = ["time_h"] + [f"XMEAS{i}" for i in range(1, 42)] + [f"XMV{i}" for i in range(1, 13)]
    if spec["ctrl"].startswith("ricker"):
        extra = list(ctrl.log.keys())
        rows = [r + [np.nan] * (len(cols) + len(extra) - len(r)) for r in rows]
        cols += extra
    df = pd.DataFrame(rows, columns=cols)
    df.insert(1, "cost_usd_h", operating_cost(df[[f"XMEAS{i}" for i in range(1, 42)]].to_numpy()))
    df.attrs["shutdown_h"] = shutdown_t
    if save:
        DATA.mkdir(exist_ok=True)
        df.to_csv(DATA / f"{spec['run_id']}.csv.gz", index=False, float_format="%.6g")
    return df


def _worker(spec):
    t0 = time.time()
    df = run(spec)
    return spec["run_id"], df.attrs["shutdown_h"], time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()

    specs = [s for s in scenario_list() if a.only in s["run_id"]]
    meta_path = DATA / "metadata.json"
    DATA.mkdir(exist_ok=True)
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    todo = [s for s in specs if not (DATA / f"{s['run_id']}.csv.gz").exists()]
    print(f"{len(specs)} runs selected, {len(todo)} to do, {a.workers} workers", flush=True)
    with ProcessPoolExecutor(a.workers) as ex:
        futs = {ex.submit(_worker, s): s for s in todo}
        for f in as_completed(futs):
            s = futs[f]
            rid, sd, secs = f.result()
            meta[rid] = dict(controller=s["ctrl"], scenario=s["name"], idv=s["idv"],
                             setpoint_change=s.get("sp", {}), seed=s["seed"], rep=s["rep"],
                             onset_h=ONSET, duration_h=DURATION, log_interval_h=LOG_EVERY * DT,
                             shutdown_h=sd, cpu_s=round(secs, 1))
            meta_path.write_text(json.dumps(dict(sorted(meta.items())), indent=1))
            print(f"done {rid:40s} shutdown={sd} ({secs:.0f} s)", flush=True)


if __name__ == "__main__":
    main()
