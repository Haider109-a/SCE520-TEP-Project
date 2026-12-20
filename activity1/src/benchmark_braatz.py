"""
Implementation check on the original Braatz TEP benchmark files
(data/braatz_benchmark: d00.dat = 500 normal training samples,
dXX_te.dat = 960 test samples with the fault introduced after sample 160).

This reproduces the experimental protocol of Russell, Chiang & Braatz (2000):
  * models trained on d00.dat only
  * (a) theoretical 99 % limits  -> false-alarm rates on d00_te.dat (their Table 3)
  * (b) limits adjusted to the 10th-highest value of d00_te.dat (alpha = 0.01)
        -> missed detection rate (MDR) and detection delay (first of 6
           consecutive exceedances) per statistic and fault (their Tables 4-5)

Output: results/benchmark_far.csv, results/benchmark_mdr.csv,
        results/benchmark_delay.csv
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from detectors import (CVADetector, PCADetector, Scaler, first_persistent,  # noqa: E402
                       select_lag_aicc)

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "data" / "braatz_benchmark"
RES = ROOT / "results"
ONSET = 160            # fault introduced after 8 h = sample 160 (0-based index 160)

# Russell et al. (2000), Table 3, false-alarm rate on the TESTING set (theoretical limits)
RUSSELL_FAR = {("PCA", "T2"): 0.014, ("PCA", "Q"): 0.016, ("DPCA", "T2"): 0.006,
               ("DPCA", "Q"): 0.281, ("CVA", "Ts2"): 0.083, ("CVA", "Tr2"): 0.126,
               ("CVA", "Q"): 0.087}


def main():
    RES.mkdir(exist_ok=True)
    Xtr = np.loadtxt(B / "d00.dat").T                    # (500, 52)
    Xn = np.loadtxt(B / "d00_te.dat")
    sc = Scaler().fit(Xtr)
    tr, nt = sc.transform(Xtr), sc.transform(Xn)
    lag, _ = select_lag_aicc([tr], max_lag=5)
    dets = [PCADetector(1).fit([tr]), PCADetector(lag).fit([tr]),
            CVADetector(lag).fit([tr])]
    orders = {d.name: d.describe() for d in dets}
    orders["AICc_lag"] = lag
    print(json.dumps(orders, indent=1))

    far_rows, mdr, dly = [], {}, {}
    for d in dets:
        sn = d.statistics(nt)
        off = len(Xn) - len(next(iter(sn.values())))     # samples lost to lagging
        for s in d.stat_names:
            adj = np.sort(sn[s])[-10]                    # 10th highest normal value
            far_rows.append(dict(method=d.name, statistic=s,
                                 theoretical_limit=d.theory[s],
                                 far_theoretical=float(np.mean(sn[s] > d.theory[s])),
                                 russell2000_far=RUSSELL_FAR[(d.name, s)],
                                 adjusted_limit=adj))
            col = f"{d.name} {s}"
            mdr[col], dly[col] = {}, {}
            for f in range(1, 22):
                st = d.statistics(sc.transform(np.loadtxt(B / f"d{f:02d}_te.dat")))[s]
                al = st > adj
                i0 = ONSET - off
                mdr[col][f] = float(1 - al[i0:].mean())
                i = first_persistent(al, i0, 6)
                dly[col][f] = None if i is None else (i - i0) * 3
    far = pd.DataFrame(far_rows)
    far.to_csv(RES / "benchmark_far.csv", index=False, float_format="%.4f")
    m = pd.DataFrame(mdr).rename_axis("fault")
    m.to_csv(RES / "benchmark_mdr.csv", float_format="%.3f")
    pd.DataFrame(dly).rename_axis("fault").to_csv(RES / "benchmark_delay.csv")
    (RES / "benchmark_orders.json").write_text(json.dumps(orders, indent=2))
    print(far.to_string(index=False))
    print(m.round(3).to_string())


if __name__ == "__main__":
    main()
