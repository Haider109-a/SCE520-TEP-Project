"""
SCE 520 - Activity 1: train, calibrate and evaluate the TEP fault detectors.

Pipeline (all paths relative to the Task 1 folder):
  1. load data/  (normal_train, normal_cal, normal_test, idvXX_rY)
  2. data analysis  -> results/data_summary.csv, figures/fig1_*, fig2_*
  3. fit detectors on normal_train ONLY (orders chosen from training data)
  4. alarm limits from normal_cal ONLY (combined 1 % alarm rate per detector)
  5. apply to normal_test and all fault runs WITHOUT the fault label
  6. metrics: detection rate, false-alarm rate, detection delay
     -> results/*.csv, results/results_tables.md, figures/fig3..fig7

Usage:  python src/evaluate.py
"""
import json
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from detectors import (CVADetector, DynamicAutoencoder, EWMAWrapper,  # noqa: E402
                       PCADetector, Scaler, alarms, calibrate_limits,
                       count_persistent_events, first_persistent, parallel_analysis,
                       select_lag_aicc)

ROOT = Path(__file__).resolve().parents[1]
DATA, RES, FIG = ROOT / "data", ROOT / "results", ROOT / "figures"
TARGET_FAR = 0.01
PERSIST = 6                     # consecutive alarms for a confirmed detection (Russell 2000)
DT_MIN = 3.0
N_FAULTS, N_REPS = 20, 3

FAULT_DESC = {
    1: "A/C feed ratio, B comp. const. (step)", 2: "B composition, A/C ratio const. (step)",
    3: "D feed temperature (step)", 4: "Reactor CW inlet temp. (step)",
    5: "Condenser CW inlet temp. (step)", 6: "A feed loss (step)",
    7: "C header pressure loss (step)", 8: "A, B, C feed composition (random)",
    9: "D feed temperature (random)", 10: "C feed temperature (random)",
    11: "Reactor CW inlet temp. (random)", 12: "Condenser CW inlet temp. (random)",
    13: "Reaction kinetics (slow drift)", 14: "Reactor CW valve (sticking)",
    15: "Condenser CW valve (sticking)", 16: "Unknown", 17: "Unknown", 18: "Unknown",
    19: "Unknown", 20: "Unknown"}

# reference palette (dataviz skill, light mode), fixed order per detector
COL = {"PCA": "#257de0", "DPCA": "#f47230", "CVA": "#00b894", "CVA-EWMA": "#6a4ce2",
       "DAE": "#ee7fac"}
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "DejaVu Sans"],
    "font.size": 9, "axes.edgecolor": AXIS, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 10, "axes.titlecolor": INK, "legend.frameon": False,
    "figure.dpi": 150, "savefig.bbox": "tight"})


# ----------------------------------------------------------------------------
def load(name):
    return pd.read_csv(DATA / name)


def var_cols(df):
    return [c for c in df.columns if c.startswith(("XMEAS", "XMV"))]


def main():
    t0 = time.time()
    RES.mkdir(exist_ok=True)
    FIG.mkdir(exist_ok=True)
    meta = {m["file"]: m for m in json.loads((DATA / "metadata.json").read_text())["runs"]}

    train = [load(f"normal_train_r{r}.csv") for r in (1, 2, 3)]
    cal = [pd.read_csv(p) for p in sorted(DATA.glob("normal_cal_r*.csv"))]
    ntest = [load(f"normal_test_r{r}.csv") for r in (1, 2, 3)]
    faults = {(f, r): load(f"idv{f:02d}_r{r}.csv")
              for f in range(1, N_FAULTS + 1) for r in range(1, N_REPS + 1)}
    cols = var_cols(train[0])

    sc = Scaler().fit(np.vstack([d[cols].values for d in train]), cols)
    dropped = [c for c, k in zip(cols, sc.keep) if not k]
    S = lambda d: sc.transform(d[cols].values)          # noqa: E731
    tr, ca = [S(d) for d in train], [S(d) for d in cal]
    print(f"monitored variables: {len(sc.names)} (dropped constant: {dropped})")

    # ------------------------------------------------------------------ 2. analysis
    data_analysis(train, faults, sc, cols, meta)

    # ------------------------------------------------------------------ 3. models
    lag, aicc = select_lag_aicc(tr, max_lag=6)
    print(f"AICc lag order l = {lag}")
    pca = PCADetector(1).fit(tr)
    dpca = PCADetector(lag).fit(tr)
    cva = CVADetector(lag).fit(tr)
    cvae = EWMAWrapper(cva, lam=0.2).fit(tr)
    dae = DynamicAutoencoder(lags=lag, bottleneck=dpca.n_pc).fit(tr)
    dets = [pca, dpca, cva, cvae, dae]
    model_info = {"monitored_variables": sc.names, "dropped_constant": dropped,
                  "AICc_by_lag": {int(k): float(v) for k, v in aicc.items()},
                  "lag": lag, "train_samples": int(sum(len(x) for x in tr)),
                  "calibration_samples": int(sum(len(x) for x in ca))}
    for d in dets:
        model_info[d.name] = d.describe()
        print(d.name, d.describe())
    scree_figure(pca, dpca, cva)

    # ------------------------------------------------------------------ 4. limits
    limits, qlev = {}, {}
    for d in dets:
        cs = [d.statistics(x) for x in ca]
        cat = {s: np.concatenate([c[s] for c in cs]) for s in d.stat_names}
        limits[d.name], qlev[d.name] = calibrate_limits(cat, TARGET_FAR)
        model_info[d.name]["limits"] = limits[d.name]
        model_info[d.name]["limit_quantile"] = qlev[d.name]
        model_info[d.name]["theoretical_99pct_limits"] = (
            None if d.theory is None else {k: float(v) for k, v in d.theory.items()})
    (RES / "model_summary.json").write_text(json.dumps(model_info, indent=2))

    # ------------------------------------------------------------------ 5. evaluate
    def run_eval(d, df):
        st = d.statistics(S(df))
        off = len(df) - len(next(iter(st.values())))
        lab = df["fault"].values[off:]
        t = df["time_h"].values[off:]
        al = alarms(st, limits[d.name])
        return st, al, lab, t

    def theo_far(d, st, mask=None):
        if d.theory is None:
            return np.nan
        al = alarms(st, d.theory)
        return float(np.mean(al if mask is None else al[mask]))

    run_rows, far_rows, store = [], [], {}
    for d in dets:
        # normal test runs
        for r, df in enumerate(ntest, 1):
            st, al, lab, t = run_eval(d, df)
            far_rows.append(dict(detector=d.name, run=f"normal_test_r{r}", samples=len(al),
                                 alarms=int(al.sum()), far=float(al.mean()),
                                 persistent_events=count_persistent_events(al, PERSIST),
                                 far_theoretical_limits=theo_far(d, st)))
            store[(d.name, "N", r)] = (st, al, t)
        # fault runs
        for (f, r), df in faults.items():
            st, al, lab, t = run_eval(d, df)
            pre, post = lab == 0, lab > 0
            i0 = int(np.argmax(post))
            onset_t = df["time_h"].values[df["fault"].values > 0][0] - 0.05
            i = first_persistent(al, i0, PERSIST)
            delay = None if i is None else round((t[i] - onset_t) * 60, 1)
            run_rows.append(dict(detector=d.name, fault=f, rep=r, post_samples=int(post.sum()),
                                 dr=float(al[post].mean()), detected=i is not None,
                                 delay_min=delay, pre_samples=int(pre.sum()),
                                 pre_far=float(al[pre].mean()),
                                 shutdown=meta[f"idv{f:02d}_r{r}.csv"]["shutdown"],
                                 **{f"dr_{s}": float((st[s][post] > limits[d.name][s]).mean())
                                    for s in d.stat_names}))
            store[(d.name, f, r)] = (st, al, t)
            far_rows.append(dict(detector=d.name, run=f"idv{f:02d}_r{r} (pre-onset)",
                                 samples=int(pre.sum()), alarms=int(al[pre].sum()),
                                 far=float(al[pre].mean()),
                                 persistent_events=count_persistent_events(al[pre], PERSIST),
                                 far_theoretical_limits=theo_far(d, st, pre)))
        print(f"evaluated {d.name}  ({time.time()-t0:.0f} s)")

    runs = pd.DataFrame(run_rows)
    runs.to_csv(RES / "per_run_metrics.csv", index=False, float_format="%.4f")
    fr = pd.DataFrame(far_rows)
    fr.to_csv(RES / "false_alarms_per_run.csv", index=False, float_format="%.4f")

    # aggregate
    far_sum = []
    for d in dets:
        a = fr[fr.detector == d.name]
        nt = a[a.run.str.startswith("normal")]
        pre = a[~a.run.str.startswith("normal")]
        tot_s, tot_a = a.samples.sum(), a.alarms.sum()
        far_sum.append(dict(detector=d.name,
                            far_normal_test=nt.alarms.sum() / nt.samples.sum(),
                            far_pre_onset=pre.alarms.sum() / pre.samples.sum(),
                            far_all_normal=tot_a / tot_s, normal_samples=int(tot_s),
                            persistent_false_alarm_events=int(a.persistent_events.sum()),
                            far_normal_test_theoretical_limits=float(
                                (nt.far_theoretical_limits * nt.samples).sum() / nt.samples.sum())))
    far_sum = pd.DataFrame(far_sum)
    far_sum.to_csv(RES / "false_alarm_summary.csv", index=False, float_format="%.4f")

    agg = []
    for (dn, f), g in runs.groupby(["detector", "fault"], sort=False):
        dl = g.delay_min.dropna()
        agg.append(dict(detector=dn, fault=f, dr_mean=g.dr.mean(), dr_min=g.dr.min(),
                        dr_max=g.dr.max(), detected_reps=int(g.detected.sum()),
                        delay_mean_min=dl.mean() if len(dl) else np.nan,
                        delay_min_min=dl.min() if len(dl) else np.nan,
                        delay_max_min=dl.max() if len(dl) else np.nan,
                        shutdown_reps=int(g.shutdown.sum()),
                        **{c: g[c].mean() for c in g.columns if c.startswith("dr_")
                           and c not in ("dr_min", "dr_max") and g[c].notna().all()}))
    agg = pd.DataFrame(agg)
    agg.to_csv(RES / "per_fault_metrics.csv", index=False, float_format="%.4f")

    write_tables(agg, far_sum, dets, model_info)
    figures(agg, far_sum, store, dets, limits, ntest)
    print(f"done in {time.time()-t0:.0f} s")


# ----------------------------------------------------------------------------
def data_analysis(train, faults, sc, cols, meta):
    """Per fault: run length, shutdown, size of the deviation from normal and the
    variables that move most (standardised mean shift after onset)."""
    rows = []
    for f in range(1, N_FAULTS + 1):
        shifts, sdr, lens, sd = [], [], [], []
        for r in range(1, N_REPS + 1):
            df = faults[(f, r)]
            Z = sc.transform(df[cols].values)[df["fault"].values > 0]
            shifts.append(np.abs(Z.mean(0)))
            sdr.append(Z.std(0))
            m = meta[f"idv{f:02d}_r{r}.csv"]
            lens.append(m["samples"])
            sd.append(m["shutdown_time_h"])
        sh = np.mean(shifts, 0)
        vr = np.mean(sdr, 0)
        top = np.argsort(sh)[::-1][:3]
        topv = np.argsort(vr)[::-1][:3]
        rows.append(dict(fault=f, description=FAULT_DESC[f],
                         shutdowns=sum(s is not None for s in sd),
                         shutdown_time_h=", ".join(f"{s - 4:.1f}" for s in sd if s is not None),
                         max_abs_mean_shift_sd=round(float(sh.max()), 2),
                         top_mean_shift_vars=", ".join(sc.names[i] for i in top),
                         max_std_ratio=round(float(vr.max()), 2),
                         top_variance_vars=", ".join(sc.names[i] for i in topv)))
    pd.DataFrame(rows).to_csv(RES / "data_summary.csv", index=False)

    # Fig 1: raw trajectories of four key variables, normal vs selected faults
    show = [("XMEAS7", "Reactor pressure (kPa)"), ("XMEAS9", "Reactor temperature (°C)"),
            ("XMEAS21", "Reactor CW outlet temp. (°C)"), ("XMV10", "Reactor CW valve (%)")]
    sel = [(0, "Normal"), (1, "IDV(1)"), (4, "IDV(4)"), (11, "IDV(11)"), (3, "IDV(3)")]
    colors = ["#9c9c9c", "#257de0", "#f47230", "#00b894", "#6a4ce2"]
    fig, axes = plt.subplots(2, 2, figsize=(10, 5.6), sharex=True)
    ref = load("normal_test_r1.csv")
    for ax, (v, lab) in zip(axes.flat, show):
        for (f, name), c in zip(sel, colors):
            df = ref if f == 0 else faults[(f, 1)]
            ax.plot(df["time_h"], df[v], lw=1.0 if f else 1.4, color=c, label=name,
                    zorder=1 if f == 0 else 2)
        ax.axvline(4, color=INK2, lw=0.8, ls="--")
        ax.set_title(lab, loc="left")
        ax.set_xlim(0, 28)
    for ax in axes[1]:
        ax.set_xlabel("Time (h); fault on at 4 h (dashed)")
    axes[0, 0].legend(ncol=5, loc="lower left", bbox_to_anchor=(0, 1.12), fontsize=8)
    fig.suptitle("Fig. 1  Process trajectories: normal run vs. selected faults (replicate 1)",
                 x=0.01, ha="left", fontsize=10, color=INK, y=1.04)
    fig.savefig(FIG / "fig1_trajectories.png")
    plt.close(fig)

    # Fig 2: heat map of standardised mean shift per fault and variable
    H = []
    for f in range(1, N_FAULTS + 1):
        s = []
        for r in range(1, N_REPS + 1):
            df = faults[(f, r)]
            s.append(np.abs(sc.transform(df[cols].values)[df["fault"].values > 0].mean(0)))
        H.append(np.mean(s, 0))
    H = np.log10(np.clip(np.array(H), 0.01, None))
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("seq", ["#f4f9ff", "#cce3fd", "#84b9f3",
                                                     "#338ced", "#1b64be", "#0e3d7e"])
    fig, ax = plt.subplots(figsize=(11, 4.6))
    im = ax.imshow(H, aspect="auto", cmap=cmap, vmin=-2, vmax=1.5)
    ax.set_yticks(range(N_FAULTS), [f"IDV({f})" for f in range(1, N_FAULTS + 1)], fontsize=7)
    ax.set_xticks(range(len(sc.names)), [n.replace("XMEAS", "M").replace("XMV", "V")
                                         for n in sc.names], fontsize=6, rotation=90)
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax, pad=0.01)
    cb.set_label("|mean shift| after onset (in normal SDs), log10")
    ax.set_title("Fig. 2  How far each variable moves from normal after each fault "
                 "(M = XMEAS, V = XMV; mean of 3 replicates)", loc="left")
    fig.savefig(FIG / "fig2_mean_shift_heatmap.png")
    plt.close(fig)


def scree_figure(pca, dpca, cva):
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.0))
    for ax, d in zip(axes[:2], (pca, dpca)):
        n, m = d.n_train, len(d.lam_all)
        _, ref = parallel_analysis(d.lam_all, n, m)
        k = np.arange(1, min(m, 60) + 1)
        ax.plot(k, d.lam_all[:len(k)], color=COL[d.name], lw=2, label="data")
        ax.plot(k, ref[:len(k)], color=INK2, lw=1.2, ls="--", label="random (parallel analysis)")
        ax.axvline(d.n_pc, color=INK2, lw=0.8)
        ax.set_yscale("log")
        ax.set_title(f"{d.name}: {d.n_pc} PCs retained", loc="left")
        ax.set_xlabel("component")
    axes[0].set_ylabel("eigenvalue")
    axes[0].legend(fontsize=7)
    ks = sorted(cva.aic)
    axes[2].plot(ks, [cva.aic[k] for k in ks], color=COL["CVA"], lw=2)
    axes[2].axvline(cva.k, color=INK2, lw=0.8)
    axes[2].set_title(f"CVA: AIC minimum at k = {cva.k} states", loc="left")
    axes[2].set_xlabel("number of CVA states k")
    axes[2].set_ylabel("AIC")
    fig.savefig(FIG / "fig3_model_order.png")
    plt.close(fig)


def fmt_delay(row):
    if row.detected_reps == 0:
        return "n.d."
    s = f"{row.delay_mean_min:.0f}"
    return s if row.detected_reps == N_REPS else f"{s} ({row.detected_reps}/{N_REPS})"


def write_tables(agg, far_sum, dets, info):
    names = [d.name for d in dets]
    lines = ["# Activity 1 - result tables (generated by src/evaluate.py)", "",
             f"Lag order l = {info['lag']} (AICc). Training samples = {info['train_samples']}, "
             f"calibration samples = {info['calibration_samples']}.", "",
             "## False alarms on normal data (limits from independent calibration runs, target 1 %)",
             "", "| Detector | FAR normal test (%) | FAR pre-onset (%) | FAR all normal (%) | "
             "persistent false-alarm episodes (>=6 in a row) | FAR normal test with theoretical 99 % limits (%) |",
             "|---|---|---|---|---|---|"]
    for _, r in far_sum.iterrows():
        lines.append(f"| {r.detector} | {100*r.far_normal_test:.2f} | {100*r.far_pre_onset:.2f} | "
                     f"{100*r.far_all_normal:.2f} | {r.persistent_false_alarm_events} | "
                     + ("n/a |" if np.isnan(r.far_normal_test_theoretical_limits)
                        else f"{100*r.far_normal_test_theoretical_limits:.1f} |"))
    lines += ["", "## Detection rate (%) per fault, mean of 3 independent test runs", "",
              "| Fault | Description | " + " | ".join(names) + " |",
              "|---|---|" + "---|" * len(names)]
    piv = agg.pivot(index="fault", columns="detector", values="dr_mean")[names] * 100
    for f in piv.index:
        lines.append(f"| IDV({f}) | {FAULT_DESC[f]} | " +
                     " | ".join(f"{piv.loc[f, n]:.1f}" for n in names) + " |")
    excl = [f for f in piv.index if f not in (3, 9, 15)]
    lines.append("| | **Mean, all 20 faults** | " +
                 " | ".join(f"**{piv[n].mean():.1f}**" for n in names) + " |")
    lines.append("| | **Mean, excl. IDV 3, 9, 15** | " +
                 " | ".join(f"**{piv.loc[excl, n].mean():.1f}**" for n in names) + " |")
    lines += ["", "## Detection delay (min) - first of 6 consecutive alarms, mean over replicates "
              "that detected; (x/3) = detected in x of 3 runs; n.d. = not detected", "",
              "| Fault | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for f in range(1, N_FAULTS + 1):
        cells = [fmt_delay(agg[(agg.detector == n) & (agg.fault == f)].iloc[0]) for n in names]
        lines.append(f"| IDV({f}) | " + " | ".join(cells) + " |")
    det_count = {n: int((agg[agg.detector == n].detected_reps == N_REPS).sum()) for n in names}
    lines.append("| **Faults detected in 3/3 runs** | " +
                 " | ".join(f"**{det_count[n]}**" for n in names) + " |")
    # CVA per statistic
    c = agg[agg.detector == "CVA"].set_index("fault")
    lines += ["", "## CVA - detection rate (%) by statistic", "",
              "| Fault | Ts2 | Tr2 | Q | combined |", "|---|---|---|---|---|"]
    for f in c.index:
        lines.append(f"| IDV({f}) | {100*c.loc[f,'dr_Ts2']:.1f} | {100*c.loc[f,'dr_Tr2']:.1f} | "
                     f"{100*c.loc[f,'dr_Q']:.1f} | {100*c.loc[f,'dr_mean']:.1f} |")
    (RES / "results_tables.md").write_text("\n".join(lines), encoding="utf-8")


def figures(agg, far_sum, store, dets, limits, ntest):
    names = [d.name for d in dets]
    fl = np.arange(1, N_FAULTS + 1)

    # Fig 4: detection rate grouped bars
    fig, ax = plt.subplots(figsize=(11, 3.6))
    w = 0.8 / len(names)
    for i, n in enumerate(names):
        a = agg[agg.detector == n].set_index("fault").loc[fl]
        ax.bar(fl + (i - (len(names) - 1) / 2) * w, 100 * a.dr_mean, width=w * 0.88,
               color=COL[n], label=n, edgecolor="white", linewidth=0.4)
    ax.axhline(100 * TARGET_FAR, color=INK2, lw=0.8, ls="--")
    ax.text(3, 3, "1 % design FAR", fontsize=7, color=INK2, ha="center")
    ax.set_xticks(fl, [f"{f}" for f in fl])
    ax.set_xlabel("Fault IDV(·)")
    ax.set_ylabel("Detection rate (%)")
    ax.set_ylim(0, 102)
    ax.set_xlim(0.4, 20.6)
    ax.legend(ncol=5, loc="lower left", bbox_to_anchor=(0, 1.0), fontsize=8)
    ax.set_title("Fig. 4  Detection rate per fault (mean of 3 independent test runs)",
                 loc="left", pad=22)
    fig.savefig(FIG / "fig4_detection_rate.png")
    plt.close(fig)

    # Fig 5: detection delay
    fig, ax = plt.subplots(figsize=(11, 3.6))
    for i, n in enumerate(names):
        a = agg[agg.detector == n].set_index("fault").loc[fl]
        ax.bar(fl + (i - (len(names) - 1) / 2) * w, a.delay_mean_min.fillna(0), width=w * 0.88,
               color=COL[n], label=n, edgecolor="white", linewidth=0.4)
        nd = a.delay_mean_min.isna()
        ax.scatter((fl + (i - (len(names) - 1) / 2) * w)[nd.values], np.full(nd.sum(), 2.2),
                   marker="x", s=12, color=COL[n], linewidths=1)
    ax.set_yscale("log")
    ax.set_ylim(2, 2000)
    ax.set_xticks(fl, [f"{f}" for f in fl])
    ax.set_xlabel("Fault IDV(·)    (× = not detected)")
    ax.set_ylabel("Detection delay (min, log)")
    ax.set_xlim(0.4, 20.6)
    ax.legend(ncol=5, loc="lower left", bbox_to_anchor=(0, 1.0), fontsize=8)
    ax.set_title("Fig. 5  Detection delay (first of 6 consecutive alarms), mean of detecting runs",
                 loc="left", pad=22)
    fig.savefig(FIG / "fig5_detection_delay.png")
    plt.close(fig)

    # Fig 6: CVA monitoring charts, every fault (replicate 1), normalised index
    fig, axes = plt.subplots(5, 4, figsize=(11, 10), sharex=True)
    for f, ax in zip(fl, axes.flat):
        st, al, t = store[("CVA", f, 1)]
        for s, c in zip(("Ts2", "Tr2", "Q"), ("#257de0", "#00b894", "#f47230")):
            ax.plot(t, st[s] / limits["CVA"][s], lw=0.7, color=c, label=s)
        ax.axhline(1, color=INK, lw=0.8)
        ax.axvline(4, color=INK2, lw=0.7, ls="--")
        ax.set_yscale("log")
        ax.set_ylim(0.05, 1e3)
        ax.set_title(f"IDV({f})", loc="left", fontsize=8)
        ax.tick_params(labelsize=7)
    for ax in axes[-1]:
        ax.set_xlabel("time (h)")
    axes[0, 0].legend(ncol=3, fontsize=7, loc="lower left", bbox_to_anchor=(0, 1.15))
    fig.suptitle("Fig. 6  CVA statistics / alarm limit (log); above 1 = alarm; fault on at 4 h",
                 x=0.01, ha="left", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "fig6_cva_charts_all_faults.png")
    plt.close(fig)

    # Fig 7: normal test run - all detectors, max normalised statistic
    fig, axes = plt.subplots(len(names), 1, figsize=(10, 7), sharex=True)
    for ax, n in zip(axes, names):
        st, al, t = store[(n, "N", 1)]
        idx = np.max([st[s] / limits[n][s] for s in st], axis=0)
        ax.plot(t, idx, color=COL[n], lw=0.8)
        ax.axhline(1, color=INK, lw=0.8)
        ax.set_yscale("log")
        far = far_sum.set_index("detector").loc[n, "far_normal_test"]
        ax.set_title(f"{n}: alarms on this run {100*al.mean():.1f} % "
                     f"(all normal test runs {100*far:.2f} %)", loc="left", fontsize=8)
    axes[-1].set_xlabel("time (h)")
    fig.suptitle("Fig. 7  Normal test run 1 (never seen in training/calibration): "
                 "max(statistic / limit)", x=0.01, ha="left", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "fig7_normal_test_run.png")
    plt.close(fig)

    # Fig 8: example close-ups for four representative faults, all detectors
    pick = [4, 5, 11, 19]
    fig, axes = plt.subplots(len(pick), 1, figsize=(10, 8), sharex=True)
    for ax, f in zip(axes, pick):
        for n in names:
            st, al, t = store[(n, f, 1)]
            idx = np.max([st[s] / limits[n][s] for s in st], axis=0)
            ax.plot(t, idx, color=COL[n], lw=0.8, label=n)
        ax.axhline(1, color=INK, lw=0.8)
        ax.axvline(4, color=INK2, lw=0.7, ls="--")
        ax.set_yscale("log")
        ax.set_title(f"IDV({f}) {FAULT_DESC[f]}", loc="left", fontsize=8)
    axes[0].legend(ncol=5, fontsize=7, loc="lower left", bbox_to_anchor=(0, 1.15))
    axes[-1].set_xlabel("time (h)")
    fig.suptitle("Fig. 8  Detector comparison on four faults (replicate 1): max(statistic / limit)",
                 x=0.01, ha="left", fontsize=10, color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "fig8_detector_comparison.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
