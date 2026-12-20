"""
Fig. 1: Ricker's (1996) plant-wide control structure drawn as a layered
signal-flow diagram (operator setpoints -> slow production/inventory/quality
loops -> production index & ratio station -> fast regulatory loops -> plant).
"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
INK, INK2, EDGE = "#191919", "#555555", "#9c9c9c"
C = dict(flow="#257de0", inv="#f47230", temp="#00b894", comp="#6a4ce2", ovr="#ee7fac")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5})


def box(ax, x, y, w, h, text, color=None, fc="white", fs=8.3):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=0.8",
                                fc=fc, ec=color or EDGE, lw=1.3 if color else 0.9))
    lines = text.split("\n")
    ax.text(x + 0.9, y + h - 1.0, lines[0], ha="left", va="top", fontsize=fs, fontweight="bold", color=INK)
    if len(lines) > 1:
        ax.text(x + 0.9, y + h - 3.0, "\n".join(lines[1:]), ha="left", va="top", fontsize=fs - 0.6,
                color=INK2, linespacing=1.25)


def header(ax, x, w, text):
    ax.text(x + w / 2, 97.5, text, ha="center", va="center", fontsize=9.5, fontweight="bold", color=INK)


def arrow(ax, x0, y0, x1, y1, color=INK2, lw=1.1, ls="-"):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, ls=ls, shrinkA=0, shrinkB=0,
                                mutation_scale=9))


def main():
    fig, ax = plt.subplots(figsize=(15.5, 10.2))
    ax.set_xlim(0, 160)
    ax.set_ylim(-5, 100)
    ax.axis("off")

    # legend row under the column headers
    items = [(C["flow"], "flow / ratio loops 1-7"), (C["inv"], "production & inventory 8-12"),
             (C["temp"], "temperature 16-17"), (C["comp"], "composition 13-15"),
             (C["ovr"], "overrides & switches 18, 19")]
    xx = 6.0
    for col, lab in items:
        ax.add_patch(FancyBboxPatch((xx, 93.0), 2.4, 1.5, boxstyle="round,pad=0.1", fc="white", ec=col, lw=1.6))
        ax.text(xx + 3.3, 93.75, lab, va="center", fontsize=7.8, color=INK)
        xx += 27.5

    # ---------------- column 1: operator setpoints (aligned with column 2) ---
    header(ax, 1, 25, "Operator (a priori) setpoints")
    sps = [("Production, stream 11", "22.95 m3/h, ramp-limited 30 %/day"),
           ("Pmax (override limit)", "2950 kPa"),
           ("Stripper level", "50 %"),
           ("Separator level", "no own setpoint:\ntracks the stripper level"),
           ("Reactor pressure", "2705 kPa (base case)"),
           ("Reactor level", "75 %"),
           ("Mol % G in product", "53.72 %, ramp-limited 50 mol%/day"),
           ("Reactor-feed yA, yAC", "54.95 %, 58.57 mol%"),
           ("Reactor temperature", "120.4 °C  (setpoint of L16)")]
    y = 90
    for name, val in sps:
        box(ax, 1, y - 7.2, 25, 7.2, f"{name}\n{val}", fs=8.0)
        y -= 9.4

    # ---------------- column 2: slow loops ---------------------------------
    header(ax, 33, 38, "Slow loops: production, inventory, quality")
    A = "→"
    loops = [
        (C["inv"], "L8  Production rate (XMEAS 17)", f"PI, Kc 1.7, Ti 366 min  {A}  Fp trim u8 (±30)"),
        (C["ovr"], "L18  Override: P > Pmax", f"PI, output ≤ 0  {A}  u18 cuts Fp"),
        (C["inv"], "L9  Stripper level (XMEAS 15)", f"PI −2e-4, 200 min  {A}  ratio r7"),
        (C["inv"], "L10  Separator level (XMEAS 12)", f"SP = stripper level; PI −1e-3, 200 min  {A}  r6"),
        (C["inv"], "L12  Reactor pressure (XMEAS 7)", f"PI −1e-4, 20 min  {A}  purge ratio r5 in [0, 0.02]"),
        (C["inv"], "L11  Reactor level (XMEAS 8)", f"PI 0.8, 60 min  {A}  separator-temperature SP"),
        (C["comp"], "L13  % G in product (XMEAS 40, 0.25 h)", f"PI −0.4, 100 min {A} Eadj; feedforward {A} r2, r3"),
        (C["comp"], "L14 yA / L15 yAC (XMEAS 23, 25; 0.1 h)", f"PI 2e-4 / 60 min, 3e-4 / 120 min {A} r1, r4"),
        (C["ovr"], "A-feed-loss switch", f"A flow lost {A} r1 = 0, r4 += r1/0.485, L14/15 frozen"),
    ]
    y = 90
    for col, a, b in loops:
        box(ax, 33, y - 7.2, 38, 7.2, f"{a}\n{b}", color=col, fs=8.0)
        y -= 9.4
    for k in range(8):
        if k == 3:          # separator level has no operator setpoint
            continue
        yy = 90 - 3.6 - 9.4 * k
        arrow(ax, 26.6, yy, 32.4, yy, color=EDGE, lw=0.9)

    # ---------------- column 3: production index & ratio station -----------
    header(ax, 78, 30, "Production index & ratio station")
    box(ax, 78, 50, 30, 38,
        "Production index Fp\n"
        "Fp = 100 · F*sp / 22.95 + u8 + u18\n\n"
        "Feed setpoints (loops 1-4)\n"
        "   SPi = ri · Fp\n\n"
        "Outlet setpoints (loops 5-7)\n"
        "   SPi = ri · (Fp − u8)\n\n"
        "r1 A, r2 D, r3 E, r4 A+C,\n"
        "r5 purge, r6 separator underflow,\n"
        "r7 stripper underflow", color=C["flow"], fc="#f4f9ff", fs=8.6)
    for yy, lab in ((86.4, "u8"), (77.0, "u18"), (67.6, "r7, r6, r5")):
        arrow(ax, 71.6, yy, 77.4, yy, color=C["inv"])
        ax.text(74.5, yy + 0.7, lab, ha="center", va="bottom", fontsize=7.2, color=INK2)
    arrow(ax, 71.6, 30.0, 86, 49.4, color=C["comp"])
    ax.text(79.0, 41.5, "r2, r3", fontsize=7.4, color=INK2)
    arrow(ax, 71.6, 20.6, 98, 49.4, color=C["comp"])
    ax.text(91.0, 36.0, "r1, r4", fontsize=7.4, color=INK2)
    box(ax, 78, 1.5, 30, 11,
        "Not used (fixed)\nrecycle valve XMV 5 (except L19)\nsteam valve XMV 9\nagitator XMV 12", fs=8.0)

    # ---------------- column 4: fast regulatory loops ----------------------
    header(ax, 114, 25, "Fast regulatory loops")
    reg = [
        (C["flow"], "L1  A feed, XMEAS 1", f"{A} XMV 3"),
        (C["flow"], "L2  D feed, XMEAS 2", f"{A} XMV 1"),
        (C["flow"], "L3  E feed, XMEAS 3", f"{A} XMV 2"),
        (C["flow"], "L4  A+C feed, XMEAS 4", f"{A} XMV 4"),
        (C["flow"], "L5  Purge, XMEAS 10", f"{A} XMV 6"),
        (C["flow"], "L6  Sep. underflow, XMEAS 14", f"{A} XMV 7"),
        (C["flow"], "L7  Product, XMEAS 17", f"{A} XMV 8"),
        (C["temp"], "L16  Reactor T, XMEAS 9", f"PI −8, 7.5 min {A} XMV 10"),
        (C["temp"], "L17  Separator T, XMEAS 11", f"PI −4, 15 min {A} XMV 11"),
        (C["ovr"], "L19  Condenser valve > 90 %", f"{A} closes recycle valve XMV 5"),
    ]
    y = 90
    for col, a, b in reg:
        box(ax, 114, y - 6.6, 25, 6.6, f"{a}\n{b}", color=col, fs=7.9)
        y -= 8.5
    for k in range(7):
        yy = 90 - 3.3 - 8.5 * k
        arrow(ax, 108.6, max(min(yy, 86.0), 52.0), 113.4, yy, color=C["flow"], lw=0.9)
    arrow(ax, 71.6, 39.4, 113.4, 18.7, color=C["temp"], ls="--")
    ax.text(101.5, 25.6, "T_sep SP (cascade)", fontsize=7.4, color=INK2, rotation=-19)

    # ---------------- column 5: plant ---------------------------------------
    box(ax, 145, 4, 14, 86,
        "TE plant\n\nreactor\ncondenser\nseparator\ncompressor\nstripper\n\n41 XMEAS\n12 XMV\n20 IDV",
        color=INK, fc="#f6f6f6", fs=9)
    for yy in (86.7, 60.0, 33.3, 8.0):
        arrow(ax, 139.6, yy, 144.4, yy, color=INK2)
    ax.text(142, 88.6, "XMV", ha="center", fontsize=7.6, color=INK2)

    # measurement feedback bus
    ax.plot([152, 152, 52, 52], [3.8, -2.2, -2.2, 3.5], color=INK2, lw=1.0, ls=":")
    arrow(ax, 52, -2.2, 52, 3.4, color=INK2)
    arrow(ax, 126, -2.2, 126, 4.0, color=INK2)
    ax.text(100, -3.6, "measurements fed back: flows, levels, pressure, temperatures (continuous) and "
                       "analysers (reactor feed 0.1 h, product 0.25 h)", ha="center", va="top", fontsize=7.6,
            color=INK2)

    fig.tight_layout()
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    fig.savefig(out / "fig1_ricker_structure.png", dpi=170)
    print("saved", out / "fig1_ricker_structure.png")


if __name__ == "__main__":
    main()
