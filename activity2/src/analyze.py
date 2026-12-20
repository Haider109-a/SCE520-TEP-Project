"""
Analyse the Activity 2 simulations: performance metrics, comparison with
Ricker's archived 1996 runs and with the simulator's built-in controller,
figures 2-6 and result tables.

    python src/analyze.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from simulate import operating_cost, ONSET  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA, RES, FIG = ROOT / "data", ROOT / "results", ROOT / "figures"
ARCH = ROOT / "reference" / "ricker_archive"
RES.mkdir(exist_ok=True); FIG.mkdir(exist_ok=True)

BASE_PROD, BASE_G, BASE_P, BASE_T = 22.949, 53.724, 2705.0, 120.40
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
COL = {"ricker": "#257de0", "builtin": "#f47230", "archive": "#00b894", "ricker-simulink2002": "#6a4ce2"}
LAB = {"ricker": "This work: Ricker structure", "builtin": "Simulator built-in controller",
       "archive": "Ricker (1996) archived run", "ricker-simulink2002": "Ricker structure, Simulink-2002 parameters"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": AXIS,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
                     "axes.titlesize": 9, "axes.titleweight": "bold", "axes.titlecolor": INK})

META = json.loads((DATA / "metadata.json").read_text())


def load_run(run_id: str) -> pd.DataFrame:
    return pd.read_csv(DATA / f"{run_id}.csv.gz")


def load_archive(n: int) -> pd.DataFrame:
    d = ARCH / f"idv{n}"
    y, u, r, t = (np.loadtxt(d / f"{k}.dat") for k in "yurt")
    df = pd.DataFrame(y[:, :41], columns=[f"XMEAS{i}" for i in range(1, 42)])
    for i in range(12):
        df[f"XMV{i + 1}"] = u[:, i]
    df.insert(0, "time_h", t[:, 0])
    df["cost_usd_h"] = operating_cost(y[:, :41])
    df["prod_target"] = r[:, 12]                    # operator production target
    df["pctG_sp"] = r[:, 33]
    df["P_sp"] = r[:, 7]
    df["u18"] = r[:, 29]
    df["Fp"] = r[:, 31]
    return df


# ---------------------------------------------------------------------------
# metrics
# ---------------------------------------------------------------------------
def _travel(post: pd.DataFrame) -> float:
    k = np.isclose((post.time_h * 2) % 1, 0, atol=1e-3) | np.isclose((post.time_h * 2) % 1, 1, atol=1e-3)
    v = post.XMV4[k].to_numpy()
    span = post.time_h[k].iloc[-1] - post.time_h[k].iloc[0] if k.sum() > 1 else np.nan
    return float(np.abs(np.diff(v)).sum() / span) if k.sum() > 1 else np.nan


def metrics(df: pd.DataFrame, ctrl: str, shutdown_h=None, prod_ref=None) -> dict:
    post = df[df.time_h >= ONSET]
    x17 = post.XMEAS17.to_numpy()
    if prod_ref is None:
        prod_ref = post["prod_sp"].to_numpy() if "prod_sp" in post and ctrl != "builtin" else np.full(len(post), BASE_PROD)
    gref = post["pctG_sp"].to_numpy() if "pctG_sp" in post and ctrl != "builtin" else np.full(len(post), BASE_G)
    dprod = x17 - prod_ref
    dg = post.XMEAS40.to_numpy() - gref
    dt = np.median(np.diff(df.time_h))
    hours = lambda m: float(m.sum() * dt)
    m = dict(
        shutdown=shutdown_h is not None,
        shutdown_after_h=(shutdown_h - ONSET) if shutdown_h is not None else np.nan,
        prod_mean=x17.mean(), prod_dev_std=dprod.std(), prod_maxdev_pct=100 * np.abs(dprod / prod_ref).max(),
        prod_within5_pct=100 * np.mean(np.abs(dprod / prod_ref) <= 0.05),
        G_dev_std=dg.std(), G_maxdev=np.abs(dg).max(), G_within5_pct=100 * np.mean(np.abs(dg) <= 5.0),
        P_max=post.XMEAS7.max(), P_min=post.XMEAS7.min(), P_std=post.XMEAS7.std(),
        P_above_2895_h=hours(post.XMEAS7 > 2895),
        T_maxdev=np.abs(post.XMEAS9 - BASE_T).max(),
        Lr_min=post.XMEAS8.min(), Lr_max=post.XMEAS8.max(),
        Ls_min=post.XMEAS12.min(), Ls_max=post.XMEAS12.max(),
        Lst_min=post.XMEAS15.min(), Lst_max=post.XMEAS15.max(),
        level_outside_h=hours((post.XMEAS8 < 50) | (post.XMEAS8 > 100) | (post.XMEAS12 < 30) |
                              (post.XMEAS12 > 100) | (post.XMEAS15 < 30) | (post.XMEAS15 > 100)),
        feedvalve_std=np.mean([post[f"XMV{i}"].std() for i in (1, 2, 3, 4)]),
        # valve travel on a common 0.5 h grid (both 3-min and 10-min logs contain it)
        xmv4_travel_per_h=_travel(post),
        cost_mean=post.cost_usd_h.mean(),
    )
    return m


def all_metrics() -> pd.DataFrame:
    rows = []
    for rid, md in META.items():
        df = load_run(rid)
        m = metrics(df, md["controller"], md["shutdown_h"])
        rows.append(dict(run_id=rid, controller=md["controller"], scenario=md["scenario"], rep=md["rep"], **m))
    for n in range(1, 16):
        df = load_archive(n)
        m = metrics(df, "archive", None, prod_ref=df.loc[df.time_h >= ONSET, "prod_target"].to_numpy())
        rows.append(dict(run_id=f"archive__IDV{n:02d}", controller="archive", scenario=f"IDV{n:02d}", rep=1, **m))
    out = pd.DataFrame(rows)
    out.to_csv(RES / "metrics_all_runs.csv", index=False, float_format="%.5g")
    return out


def summarise(m: pd.DataFrame) -> pd.DataFrame:
    num = [c for c in m.columns if c not in ("run_id", "controller", "scenario", "rep", "shutdown")]
    g = m.groupby(["controller", "scenario"])
    s = g[num].mean()
    s["shutdowns"] = g["shutdown"].sum().astype(int)
    s["runs"] = g["shutdown"].size()
    s = s.reset_index()
    s.to_csv(RES / "metrics_summary.csv", index=False, float_format="%.5g")
    return s


# ---------------------------------------------------------------------------
# setpoint tests: settling times
# ---------------------------------------------------------------------------
def settling(df, col, target, tol, start=ONSET, smooth_h=1.0):
    """Time after `start` from which the 1-h moving average of `col` stays
    within +-tol of `target` until the end of the run."""
    d = df[df.time_h >= start]
    w = max(1, int(round(smooth_h / np.median(np.diff(df.time_h)))))
    s = d[col].rolling(w, min_periods=1).mean().to_numpy()
    ok = np.abs(s - target) <= tol
    if not ok[-1]:
        return np.nan
    bad = np.where(~ok)[0]
    k = bad[-1] + 1 if len(bad) else 0
    return float(d.time_h.iloc[k] - start)


def setpoint_table(m: pd.DataFrame) -> pd.DataFrame:
    rows = []
    tests = {"SP_production-15pct": ("XMEAS17", 0.85 * BASE_PROD, 0.02 * BASE_PROD, "production, m3/h"),
             "SP_mix_50G-40G": ("XMEAS40", None, 1.0, "mol% G"),
             "SP_pressure-60kPa": ("XMEAS7", BASE_P - 60, 10.0, "reactor pressure, kPa")}
    for rid, md in META.items():
        if md["scenario"] not in tests:
            continue
        col, tgt, tol, unit = tests[md["scenario"]]
        df = load_run(rid)
        if tgt is None:
            tgt = md["setpoint_change"]["pct_G"]
        rec = m[m.run_id == rid].iloc[0]
        post = df[df.time_h >= ONSET]
        rows.append(dict(test=md["scenario"], rep=md["rep"], variable=unit, new_setpoint=tgt,
                         settling_h=settling(df, col, tgt, tol), tolerance=tol,
                         prod_within5_pct=rec.prod_within5_pct, G_maxdev=rec.G_maxdev,
                         P_max=rec.P_max, P_min=rec.P_min, Lr_range=f"{rec.Lr_min:.1f}-{rec.Lr_max:.1f}",
                         cost_start=df[df.time_h < ONSET].cost_usd_h.mean(),
                         cost_last10h=post[post.time_h >= post.time_h.max() - 10].cost_usd_h.mean(),
                         cost_peak=post.cost_usd_h.rolling(20, min_periods=1).mean().max(),
                         shutdown=rec.shutdown))
    t = pd.DataFrame(rows)
    t.to_csv(RES / "setpoint_tests.csv", index=False, float_format="%.4g")
    return t


# ---------------------------------------------------------------------------
# figures
# ---------------------------------------------------------------------------
def style(ax, ylabel=None, xlabel="time (h)"):
    if ylabel:
        ax.set_ylabel(ylabel)
    if xlabel:
        ax.set_xlabel(xlabel)
    ax.tick_params(length=0)


def fig_normal():
    a, b = load_run("ricker__normal__r1"), load_run("builtin__normal__r1")
    panels = [("XMEAS17", "Production, stream 11 (m3/h)"), ("XMEAS40", "G in product (mol%)"),
              ("XMEAS7", "Reactor pressure (kPa)"), ("XMEAS8", "Reactor level (%)"),
              ("XMEAS15", "Stripper level (%)"), ("cost_usd_h", "Operating cost ($/h)")]
    fig, axs = plt.subplots(3, 2, figsize=(11, 8.2), sharex=True)
    for ax, (c, lab) in zip(axs.flat, panels):
        for df, k in ((b, "builtin"), (a, "ricker")):
            ax.plot(df.time_h, df[c], color=COL[k], lw=1.1 if k == "ricker" else 0.9, label=LAB[k])
        ax.set_title(lab, loc="left")
        style(ax, xlabel="time (h)" if ax in axs[-1] else None)
    axs[0, 0].legend(loc="lower left", fontsize=8)
    fig.suptitle("Normal operation, 50 h from the base case (seed 1)", x=0.01, ha="left", fontsize=10,
                 fontweight="bold", color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "fig2_normal_operation.png", dpi=170)
    plt.close(fig)


def fig_setpoints():
    tests = [("SP_production-15pct", "Production −15 %"), ("SP_mix_50G-40G", "Product mix 50G/50H → 40G/60H"),
             ("SP_pressure-60kPa", "Reactor pressure −60 kPa")]
    rows = [("XMEAS17", "prod_sp", "Production (m3/h)"), ("XMEAS40", "pctG_sp", "G in product (mol%)"),
            ("XMEAS7", "P_sp", "Reactor pressure (kPa)"), ("cost_usd_h", None, "Operating cost ($/h)")]
    fig, axs = plt.subplots(4, 3, figsize=(12, 9.5), sharex=True)
    for j, (sc, title) in enumerate(tests):
        df = load_run(f"ricker__{sc}__r1")
        for i, (c, spc, lab) in enumerate(rows):
            ax = axs[i, j]
            ax.plot(df.time_h, df[c], color=COL["ricker"], lw=1.0, label="measured")
            if spc:
                ax.plot(df.time_h, df[spc], color=INK2, lw=1.0, ls="--", label="setpoint (ramp-limited)")
            if i == 0:
                ax.set_title(title, loc="left")
            if j == 0:
                ax.set_ylabel(lab)
            style(ax, xlabel="time (h)" if i == 3 else None)
    axs[0, 0].legend(loc="lower left", fontsize=7.8)
    fig.suptitle("Downs & Vogel setpoint changes with the Ricker structure (change at t = 1 h, seed 1)",
                 x=0.01, ha="left", fontsize=10, fontweight="bold", color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "fig3_setpoint_changes.png", dpi=170)
    plt.close(fig)


def fig_disturbance_summary(m: pd.DataFrame):
    scen = [f"IDV{k:02d}" for k in range(1, 21)] + ["IDV12+15"]
    labels = [s.replace("IDV0", "").replace("IDV", "") for s in scen]
    panels = [("prod_dev_std", "Production deviation, std (m3/h)"),
              ("G_dev_std", "G in product deviation, std (mol%)"),
              ("P_max", "Maximum reactor pressure (kPa)")]
    fig, axs = plt.subplots(3, 1, figsize=(12, 9), sharex=True)
    x = np.arange(len(scen))
    offs = {"ricker": -0.22, "archive": 0.0, "builtin": 0.22}
    for ax, (c, lab) in zip(axs, panels):
        for k in ("ricker", "archive", "builtin"):
            d = m[m.controller == k]
            ys, lo, hi, xs, sd = [], [], [], [], []
            for i, s in enumerate(scen):
                r = d[d.scenario == s]
                if r.empty:
                    continue
                ok = r[~r.shutdown]
                if len(ok):
                    xs.append(i + offs[k]); ys.append(ok[c].mean()); lo.append(ok[c].min()); hi.append(ok[c].max())
                if r.shutdown.any():
                    sd.append(i + offs[k])
            ys, lo, hi = map(np.array, (ys, lo, hi))
            ax.vlines(xs, lo, hi, color=COL[k], lw=1.4)
            ax.plot(xs, ys, "o", ms=5.5, color=COL[k], mec="white", mew=0.8, label=LAB[k])
            if sd:
                yl = ax.get_ylim()
                ax.plot(sd, [np.nanmax(m[c]) * 1.0] * len(sd), "x", ms=7, mew=1.8, color=COL[k],
                        label=f"{LAB[k]}: shutdown" if c == "prod_dev_std" else None)
        if c == "P_max":
            ax.axhline(2895, color=INK2, lw=0.9, ls="--")
            ax.text(len(scen) - 0.5, 2898, "normal operating limit 2895 kPa", ha="right", va="bottom",
                    fontsize=7.5, color=INK2)
        ax.set_title(lab, loc="left")
        style(ax, xlabel=None)
    axs[-1].set_xticks(x, labels)
    axs[-1].set_xlabel("disturbance IDV (onset t = 1 h; dots = mean of seeds, bars = range)")
    axs[0].legend(loc="upper center", fontsize=7.8, ncol=4, frameon=False,
                  bbox_to_anchor=(0.5, 1.25))
    fig.tight_layout()
    fig.savefig(FIG / "fig4_disturbance_summary.png", dpi=170)
    plt.close(fig)


def fig_vs_archive():
    idvs = [1, 6, 8, 13]
    rows = [("XMEAS17", "Production (m3/h)"), ("XMEAS7", "Reactor pressure (kPa)"),
            ("XMEAS15", "Stripper level (%)"), ("XMEAS40", "G in product (mol%)")]
    fig, axs = plt.subplots(4, 4, figsize=(13, 9.5), sharex=True)
    for j, n in enumerate(idvs):
        arc = load_archive(n)
        mine = load_run(f"ricker__IDV{n:02d}__r1")
        bi = load_run(f"builtin__IDV{n:02d}__r1")
        for i, (c, lab) in enumerate(rows):
            ax = axs[i, j]
            ax.plot(bi.time_h, bi[c], color=COL["builtin"], lw=0.8, alpha=0.9, label=LAB["builtin"])
            ax.plot(arc.time_h, arc[c], color=COL["archive"], lw=1.2, label=LAB["archive"])
            ax.plot(mine.time_h, mine[c], color=COL["ricker"], lw=1.0, label=LAB["ricker"])
            if i == 0:
                ax.set_title(f"IDV({n})", loc="left")
            if j == 0:
                ax.set_ylabel(lab)
            style(ax, xlabel="time (h)" if i == 3 else None)
    axs[0, 0].legend(loc="upper right", fontsize=7.2)
    fig.suptitle("Comparison with Ricker's own archived closed-loop runs (same protocol: base case, onset 1 h)",
                 x=0.01, ha="left", fontsize=10, fontweight="bold", color=INK)
    fig.tight_layout()
    fig.savefig(FIG / "fig5_comparison_with_ricker_archive.png", dpi=170)
    plt.close(fig)


def fig_variant():
    idvs = [1, 6]
    rows = [("XMEAS15", "Stripper level (%)"), ("XMEAS7", "Reactor pressure (kPa)"),
            ("XMEAS17", "Production (m3/h)")]
    fig, axs = plt.subplots(3, 2, figsize=(11, 7.5), sharex=True)
    for j, n in enumerate(idvs):
        a = load_run(f"ricker__IDV{n:02d}__r1")
        b = load_run(f"ricker-simulink2002__IDV{n:02d}__r1")
        for i, (c, lab) in enumerate(rows):
            ax = axs[i, j]
            ax.plot(b.time_h, b[c], color=COL["ricker-simulink2002"], lw=1.0, label=LAB["ricker-simulink2002"])
            ax.plot(a.time_h, a[c], color=COL["ricker"], lw=1.0, label="Ricker structure, 1996 parameters (default)")
            if i == 0:
                ax.set_title(f"IDV({n})", loc="left")
            if j == 0:
                ax.set_ylabel(lab)
            style(ax, xlabel="time (h)" if i == 2 else None)
    axs[0, 0].legend(loc="upper right", fontsize=7.6)
    fig.tight_layout()
    fig.savefig(FIG / "fig6_parameter_variant.png", dpi=170)
    plt.close(fig)


# ---------------------------------------------------------------------------
# markdown tables
# ---------------------------------------------------------------------------
def md_table(df: pd.DataFrame, fmt: dict) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            f = fmt.get(c)
            cells.append(f.format(v) if (f and isinstance(v, (int, float, np.floating)) and not pd.isna(v)) else
                         ("-" if (isinstance(v, float) and pd.isna(v)) else str(v)))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def tables(s: pd.DataFrame, sp: pd.DataFrame):
    out = []
    # disturbance table
    scen = [f"IDV{k:02d}" for k in range(1, 21)] + ["IDV12+15"]
    rows = []
    for sc in ["normal"] + scen:
        rec = {"case": sc}
        for k, tag in (("ricker", "R"), ("archive", "A"), ("builtin", "B")):
            r = s[(s.controller == k) & (s.scenario == sc)]
            if r.empty:
                rec.update({f"shutdowns {tag}": "-", f"prod std {tag}": np.nan, f"G std {tag}": np.nan,
                            f"Pmax {tag}": np.nan, f"cost {tag}": np.nan})
                continue
            r = r.iloc[0]
            rec[f"shutdowns {tag}"] = f"{int(r.shutdowns)}/{int(r.runs)}"
            rec[f"prod std {tag}"] = r.prod_dev_std
            rec[f"G std {tag}"] = r.G_dev_std
            rec[f"Pmax {tag}"] = r.P_max
            rec[f"cost {tag}"] = r.cost_mean
        rows.append(rec)
    dt = pd.DataFrame(rows)
    order = ["case"] + [f"{m} {t}" for m in ("shutdowns", "prod std", "G std", "Pmax", "cost") for t in "RAB"]
    dt = dt[order]
    dt.to_csv(RES / "table_disturbances.csv", index=False, float_format="%.4g")
    fmt = {c: "{:.2f}" for c in dt.columns if "std" in c}
    fmt.update({c: "{:.0f}" for c in dt.columns if c.startswith(("Pmax", "cost"))})
    out.append("## Disturbance rejection (R = this work, Ricker structure, mean of seeds (3 for IDV 1-17, 2 for IDV18, 1 for IDV 19, 20, 12+15); "
               "A = Ricker's archived 1996 run; B = built-in controller, seed 1)\n\n" + md_table(dt, fmt))

    # extra Ricker-structure detail table
    r = s[s.controller == "ricker"].set_index("scenario").loc[["normal"] + scen]
    det = r[["prod_within5_pct", "G_maxdev", "G_within5_pct", "P_above_2895_h", "T_maxdev", "Lr_min", "Lr_max",
             "Ls_min", "Ls_max", "Lst_min", "Lst_max", "level_outside_h", "feedvalve_std", "xmv4_travel_per_h"]]
    det = det.reset_index().rename(columns={"scenario": "case"})
    det.to_csv(RES / "table_ricker_detail.csv", index=False, float_format="%.4g")
    out.append("## Ricker structure: constraint and variability detail (mean of seeds)\n\n" +
               md_table(det, {c: "{:.1f}" for c in det.columns if c != "case"}))

    # normal operation comparison
    nm = s[s.scenario == "normal"].set_index("controller")
    keys = ["prod_dev_std", "prod_within5_pct", "G_dev_std", "P_std", "T_maxdev", "feedvalve_std",
            "xmv4_travel_per_h", "cost_mean"]
    tn = nm.loc[[k for k in ("ricker", "ricker-simulink2002", "builtin") if k in nm.index], keys].T.reset_index()
    tn.columns = ["metric"] + [LAB[c] for c in tn.columns[1:]]
    tn.to_csv(RES / "table_normal_operation.csv", index=False, float_format="%.4g")
    out.append("## Normal operation\n\n" + md_table(tn, {c: "{:.3f}" for c in tn.columns[1:]}))

    # setpoint tests
    g = sp.groupby("test").agg(new_setpoint=("new_setpoint", "first"), tolerance=("tolerance", "first"),
                               settling_h_mean=("settling_h", "mean"), settling_h_min=("settling_h", "min"),
                               settling_h_max=("settling_h", "max"), prod_within5_pct=("prod_within5_pct", "mean"),
                               G_maxdev=("G_maxdev", "mean"), P_max=("P_max", "max"), P_min=("P_min", "min"),
                               cost_start=("cost_start", "mean"), cost_peak=("cost_peak", "mean"),
                               cost_last10h=("cost_last10h", "mean"), shutdowns=("shutdown", "sum")).reset_index()
    g.to_csv(RES / "table_setpoint_tests.csv", index=False, float_format="%.4g")
    out.append("## Setpoint changes (Ricker structure, 1 seed)\n\n" +
               md_table(g, {c: "{:.2f}" for c in g.columns if c not in ("test",)}))

    # variant table
    v = s[s.controller.isin(["ricker", "ricker-simulink2002"]) &
          s.scenario.isin(["normal", "IDV01", "IDV06", "IDV08", "IDV13"])]
    v = v[["controller", "scenario", "shutdowns", "runs", "prod_dev_std", "G_dev_std", "P_max", "Lst_min", "Lst_max",
           "Ls_min", "Ls_max", "cost_mean"]].sort_values(["scenario", "controller"])
    v.to_csv(RES / "table_parameter_variant.csv", index=False, float_format="%.4g")
    out.append("## 1996 vs Simulink-2002 parameterisation\n\n" +
               md_table(v, {c: "{:.2f}" for c in v.columns if c not in ("controller", "scenario", "shutdowns", "runs")}))
    (RES / "results_tables.md").write_text("\n\n".join(out) + "\n", encoding="utf-8")


def main():
    m = all_metrics()
    s = summarise(m)
    sp = setpoint_table(m)
    tables(s, sp)
    fig_normal()
    fig_setpoints()
    fig_disturbance_summary(m)
    fig_vs_archive()
    fig_variant()
    print("metrics:", len(m), "runs;  tables and figures written")


if __name__ == "__main__":
    main()
