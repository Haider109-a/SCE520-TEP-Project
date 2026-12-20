"""
Recover the controller tuning and structural details behind Ricker's archived
1996 closed-loop runs (reference/ricker_archive, from
https://depts.washington.edu/control/LARRY/TE/IDVs/), and compare them with
the parameters in his later Simulink file (MultiLoop_mode1.mdl).

Each PI loop in velocity form integrates to the position form
    u_k = Kc * e_k + (Kc / Ti) * sum_j e_j * dt + c ,
so Kc and Ti can be estimated by linear regression of the logged controller
output on the error and the integrated error.  The noisy error e_k is
instrumented with (e_{k-1} + e_{k+1}) / 2 (instrumental-variable estimate),
which removes the attenuation bias that measurement noise causes in Kc.
Runs are pooled (one intercept per run); IDV(6) is excluded because its
loops are switched by the feed-loss logic.

Output: results/ricker_identified_tunings.csv and a printed structure check.
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ARCH = ROOT / "reference" / "ricker_archive"
DT = 1.0 / 6.0  # archive sampling period, h


def load(n):
    d = ARCH / f"idv{n}"
    return {k: np.loadtxt(d / f"{k}.dat") for k in "yrut"}


RUNS = {n: load(n) for n in range(1, 16)}
POOL = [n for n in RUNS if n != 6]


def pooled_iv(err_fn, out_fn):
    A_l, Z_l, u_l = [], [], []
    for j, n in enumerate(POOL):
        D = RUNS[n]
        e = err_fn(D["y"], D["r"])
        u = out_fn(D["r"])
        A = np.zeros((len(e), 2 + len(POOL)))
        A[:, 0] = e
        A[:, 1] = np.cumsum(e) * DT
        A[:, 2 + j] = 1.0
        Z = A.copy()
        Z[:, 0] = np.r_[e[0], (e[:-2] + e[2:]) / 2, e[-1]]
        A_l.append(A); Z_l.append(Z); u_l.append(u)
    A, Z, u = np.vstack(A_l), np.vstack(Z_l), np.concatenate(u_l)
    c = np.linalg.solve(Z.T @ A, Z.T @ u)
    kc, ki = c[0], c[1]
    return kc, kc / ki * 60.0


def ya(y):
    return 100 * y[:, 22] / (y[:, 22] + y[:, 24])


LOOPS = [
    # loop, description, error fn, output fn, Simulink Kc, Simulink Ti [min]
    (8, "production rate -> Fp trim u8", lambda y, r: r[:, 12] - y[:, 16], lambda r: r[:, 32], 3.2, 120),
    (9, "stripper level -> r7", lambda y, r: r[:, 10] - y[:, 14], lambda r: r[:, 27], -2e-4, 200),
    (10, "separator level (SP = stripper level) -> r6", lambda y, r: y[:, 14] - y[:, 11], lambda r: r[:, 26], -1e-3, 200),
    (13, "%G in product -> Eadj", lambda y, r: r[:, 33] - y[:, 39], lambda r: r[:, 34], -0.4, 100),
    (14, "yA -> r1", lambda y, r: r[:, 15] - ya(y), lambda r: r[:, 21], 2e-4, 60),
    (15, "yAC -> r1 + r4", lambda y, r: r[:, 16] - (y[:, 22] + y[:, 24]), lambda r: r[:, 21] + r[:, 24], 3e-4, 120),
]


def main():
    rows = []
    for loop, desc, fe, fu, kc_s, ti_s in LOOPS:
        kc, ti = pooled_iv(fe, fu)
        rows.append(dict(loop=loop, description=desc, Kc_identified=kc, Ti_identified_min=ti,
                         Kc_simulink=kc_s, Ti_simulink_min=ti_s))

    # Loop 18 (pressure override): integral rate from the IDV(6) run
    D = RUNS[6]
    y, r, t = D["y"], D["r"], D["t"][:, 0]
    act = np.where(r[:, 29] < -0.01)[0]
    k0, k1 = act[0], act[0] + 12          # first 2 h of override action
    e = 2950.0 - y[k0:k1, 6]
    ki18 = -(r[k1, 29] - r[k0, 29]) / (-(e.sum()) * DT)
    rows.append(dict(loop=18, description="max reactor pressure -> Fp (integral rate Kc/Ti, per kPa h)",
                     Kc_identified=np.nan, Ti_identified_min=np.nan, Kc_simulink=np.nan,
                     Ti_simulink_min=np.nan, Ki_identified=ki18))
    df = pd.DataFrame(rows)
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    df.to_csv(out / "ricker_identified_tunings.csv", index=False, float_format="%.4g")
    print(df.to_string(index=False))

    # ---- structural checks ------------------------------------------------
    print("\nStructure checks on the archived signals")
    res_fp, res_fpu8 = [], []
    for n in POOL:
        r = RUNS[n]["r"]
        for col, rc in ((4, 25), (5, 26), (6, 27)):       # purge, sep, stripper SPs
            res_fp.append(np.abs(r[:, col] - r[:, rc] * r[:, 31]).max())
            res_fpu8.append(np.abs(r[:, col] - r[:, rc] * (r[:, 31] - r[:, 32])).max())
    print(f"  flows 5-7: max |SP - r*Fp| = {max(res_fp):.4f},  max |SP - r*(Fp-u8)| = {max(res_fpu8):.2e}")
    feeds = max(np.abs(RUNS[n]["r"][:, c] - RUNS[n]["r"][:, rc] * RUNS[n]["r"][:, 31]).max()
                for n in POOL for c, rc in ((0, 21), (1, 22), (2, 23), (3, 24)))
    print(f"  feeds 1-4: max |SP - r*Fp| = {feeds:.2e}")
    cc = np.mean([np.corrcoef(RUNS[n]["r"][:, 9], RUNS[n]["y"][:, 14])[0, 1] for n in POOL])
    print(f"  separator-level setpoint vs measured stripper level: mean correlation {cc:.3f}")
    r5 = np.concatenate([RUNS[n]["r"][:, 25] for n in RUNS])
    print(f"  purge ratio r5 range: [{r5.min():.4f}, {r5.max():.4f}]  (upper clamp 0.02)")
    r6 = RUNS[6]["r"]
    k = np.argmax(r6[:, 21] == 0)
    print(f"  IDV(6): r1 -> 0 at t = {t[k]:.2f} h, r4 jump = {r6[k, 24] - r6[k - 1, 24]:.5f}, "
          f"r1 before = {r6[k - 1, 21]:.5f} (ratio {(r6[k, 24] - r6[k - 1, 24]) / r6[k - 1, 21]:.2f}); "
          f"r1, r4 constant afterwards: {np.ptp(r6[k:, 21]) == 0 and np.ptp(r6[k:, 24]) == 0}")


if __name__ == "__main__":
    main()
