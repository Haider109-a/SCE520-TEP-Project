"""
Ricker (1996) plant-wide decentralized control structure for the Tennessee
Eastman process, implemented for the jkitchin/tennessee-eastman-profbraatz
Python simulator.

Source of the structure and tuning
----------------------------------
* N.L. Ricker, "Decentralized control of the Tennessee Eastman Challenge
  Process", J. Process Control 6(4), 205-221, 1996.
* Ricker's own Simulink implementation of the strategy, MultiLoop_mode1.mdl
  and MultiLoop_mode3.mdl in temex.zip, downloaded from
  https://depts.washington.edu/control/LARRY/TE/download.html. All gains,
  reset times, sampling periods, rate limits and feedforward polynomials
  below were read from those files (see reference/ricker_simulink_blocks.txt).
* Base-case setpoints and override limits come from Ricker's archived
  closed-loop runs (IDVs/idvN.zip, r.dat), which start at the Downs and Vogel
  base case.

Loop numbering follows Ricker (1996):
  1-7   flow loops on the 7 flows, setpoint = r_i * Fp
  8     production rate (stream 11)  -> Fp trim
  9     stripper level               -> r7 (stripper underflow ratio)
  10    separator level              -> r6 (separator underflow ratio)
  11    reactor level                -> separator temperature setpoint
  12    reactor pressure             -> r5 (purge ratio)
  13    %G in product                -> Eadj (D/E feed trim) + feedforward
  14    yA  = 100*x23/(x23+x25)      -> r1   (sampled every 0.1 h)
  15    yAC = x23+x25                -> r1+r4 (sampled every 0.1 h)
  16    reactor temperature          -> reactor coolant valve (XMV 10)
  17    separator temperature        -> condenser coolant valve (XMV 11)
  18    maximum reactor pressure     -> reduces Fp (override)
  19    condenser valve near limit   -> recycle valve (override)
Fixed: recycle valve (XMV 5, except under loop 19), steam valve (XMV 9),
agitator (XMV 12).

All PI controllers are in velocity form (exactly as in Ricker's TElib
"Vel PI" block):  du = Kc*[(e_k - e_{k-1}) + (Ts/Ti)*e_k],  e = SP - PV.
Time unit throughout is hours.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import numpy as np

TS = 1.0 / 3600.0  # controller period [h] = simulator integration step (1 s)


@dataclass
class VelPI:
    """Velocity-form PI with output clamping (Ricker's 'Discrete PI' block)."""
    kc: float
    ti: float            # reset time [h]
    ts: float            # sampling period [h]
    out: float           # current output (initial value = bumpless start)
    lo: float = -np.inf
    hi: float = np.inf
    e_old: float | None = None

    def step(self, sp: float, pv: float) -> float:
        e = sp - pv
        if self.e_old is None:          # bumpless: no proportional kick at start
            self.e_old = e
        du = self.kc * ((e - self.e_old) + self.ts / self.ti * e)
        self.e_old = e
        self.out = float(np.clip(self.out + du, self.lo, self.hi))
        return self.out


# Base-case (Downs & Vogel Mode 1) steady state used to initialise the loops
BASE = dict(
    x1=0.25052, x2=3664.0, x3=4509.3, x4=9.3477, x10=0.33712, x14=25.16,
    x17=22.949, x11=80.109, x23=32.188, x25=26.383, x40=53.724,
    P=2705.0, level=75.0, T=120.40, sep_level=50.0, strip_level=50.0,
    xmv=np.array([63.053, 53.980, 24.644, 61.302, 22.210, 40.064,
                  38.100, 46.534, 47.446, 41.106, 18.114, 50.000]),
)

# Ricker's %G feedforward (MultiLoop_mode1.mdl, blocks P2 and P3):
#   r2 = P2(%G_sp) - 32*Eadj/Fp ,  r3 = P3(%G_sp) + 46*Eadj/Fp
P2 = np.array([1.5192e-3, 5.9446e-1, 2.7690e-1])
P3 = np.array([-1.1377e-3, -8.0893e-1, 9.1060e+1])


@dataclass
class Setpoints:
    """Operator setpoints (the 'a priori' CVs of Ricker's design)."""
    production: float = BASE["x17"]      # stream 11, m3/h
    pct_G: float = BASE["x40"]           # mol% G in product
    pressure: float = BASE["P"]          # reactor pressure, kPa
    reactor_level: float = BASE["level"] # %
    sep_level: float = BASE["sep_level"]
    strip_level: float = BASE["strip_level"]
    reactor_T: float = BASE["T"]         # deg C
    yA: float = 100 * BASE["x23"] / (BASE["x23"] + BASE["x25"])  # 54.955
    yAC: float = BASE["x23"] + BASE["x25"]                       # 58.571
    p_max: float = 2950.0                # loop 18 override limit, kPa
    recycle_valve: float = BASE["xmv"][4]
    steam_valve: float = BASE["xmv"][8]
    agitator: float = BASE["xmv"][11]
    condenser_valve_max: float = 90.0    # loop 19 threshold, %


class RickerController:
    """Ricker (1996) decentralized controller.  Call `calculate` every 1 s."""

    # Production-index scaling: Fp = 100 when production = base case
    FP_PER_M3H = 100.0 / BASE["x17"]
    PROD_RATE_LIMIT = 0.3 * 22.95 / 24.0   # m3/h per h  (30 % per day)
    PCTG_RATE_LIMIT = 50.0 / 24.0          # mol% per h

    VARIANTS = ("ricker1996", "simulink2002")

    def __init__(self, sp: Setpoints | None = None, *,
                 variant: str = "ricker1996",
                 use_overrides: bool = True,
                 override18=(0.3, 2.4)):     # (Kc [Fp/kPa], Ti [h])
        """
        variant
          "ricker1996"   : the implementation behind Ricker's archived 1996
                           closed-loop runs (default). Differs from his later
                           Simulink file in four places, all confirmed from
                           the archived r.dat signals (see report, Sec. 4):
                           loop 8 Kc = 1.7, Ti = 366 min (identified);
                           separator-level setpoint = measured stripper level;
                           purge ratio r5 limited to [0, 0.02];
                           flows 5-7 use (Fp - u8) instead of Fp.
          "simulink2002" : exactly the parameters of MultiLoop_mode1.mdl.
        override18
          Loop 18 PI.  The integral rate Kc/Ti = 0.125 Fp/(kPa h) was
          identified from Ricker's IDV(6) archive run.  Ricker's Kc is not
          identifiable from 10-min data; Kc = 0.3 Fp/kPa is our own choice and
          limits the pressure overshoot above Pmax.
        """
        if variant not in self.VARIANTS:
            raise ValueError(variant)
        self.variant = variant
        self.sp = sp or Setpoints()
        self.use_overrides = use_overrides
        b = BASE
        self.prod_sp = self.sp.production      # rate-limited working setpoints
        self.g_sp = self.sp.pct_G

        # --- ratios r_i (flow per unit Fp) at the base case --------------
        self.r = {1: b["x1"] / 100, 4: b["x4"] / 100, 5: b["x10"] / 100,
                  6: b["x14"] / 100, 7: b["x17"] / 100}
        # Ricker's polynomials were fitted at his optimised Mode 1
        # (P = 2800 kPa, 53.8 %G).  At the Downs & Vogel base case they are
        # biased, so a constant offset is added to each polynomial so that the
        # feedforward reproduces the base-case D and E flows with Eadj = 0.
        g = self.g_sp
        self.b2 = b["x2"] / 100 - np.polyval(P2, g)
        self.b3 = b["x3"] / 100 - np.polyval(P3, g)
        self.eadj0 = 0.0

        # --- loops ----------------------------------------------------------
        flow_ti = 0.001 / 60.0
        xmv = b["xmv"]
        self.flow = {  # name: (PI, xmeas index, ratio key, xmv index)
            "A":     (VelPI(0.01,   flow_ti, TS, xmv[2], 0, 100), 0, 1, 2),
            "D":     (VelPI(1.6e-6, flow_ti, TS, xmv[0], 0, 100), 1, 2, 0),
            "E":     (VelPI(1.8e-6, flow_ti, TS, xmv[1], 0, 100), 2, 3, 1),
            "AC":    (VelPI(0.003,  flow_ti, TS, xmv[3], 0, 100), 3, 4, 3),
            "purge": (VelPI(0.01,   flow_ti, TS, xmv[5], 0, 100), 9, 5, 5),
            "sep":   (VelPI(4e-4,   flow_ti, TS, xmv[6], 0, 100), 13, 6, 6),
            "strip": (VelPI(4e-4,   flow_ti, TS, xmv[7], 0, 100), 16, 7, 7),
        }
        if variant == "ricker1996":
            self.L8 = VelPI(1.7, 366 / 60, TS, 0.0, -30, 30)          # production
            r5_hi = 0.02
        else:
            self.L8 = VelPI(3.2, 120 / 60, TS, 0.0, -30, 30)
            r5_hi = 100.0
        self.L9 = VelPI(-2e-4, 200 / 60, TS, self.r[7], 0, 100)       # stripper level
        self.L10 = VelPI(-1e-3, 200 / 60, TS, self.r[6], 0, 100)      # separator level
        self.L11 = VelPI(0.8, 60 / 60, TS, b["x11"], 0, 120)          # reactor level
        self.L12 = VelPI(-1e-4, 20 / 60, TS, self.r[5], 0, r5_hi)       # reactor pressure
        self.L13 = VelPI(-0.4, 100 / 60, TS, self.eadj0)              # %G -> Eadj
        self.L14 = VelPI(2e-4, 1.0, 0.1, 0.0)                         # yA  (0.1 h)
        self.L15 = VelPI(3e-4, 2.0, 0.1, 0.0)                         # yAC (0.1 h)
        self.L16 = VelPI(-8.0, 7.5 / 60, TS, xmv[9], 0, 100)          # reactor T
        self.L17 = VelPI(-4.0, 15 / 60, TS, xmv[10], 0, 100)          # separator T
        kc18, ti18 = override18
        self.L18 = VelPI(kc18, ti18, TS, 0.0, -60, 0)                 # P override
        # A-feed-loss logic (present in Ricker's archived IDV(6) run): when
        # the A feed is lost, r1 is set to 0, the lost A is replaced through
        # stream 4 (r4 += r1/0.485; stream 4 is 48.5 mol% A) and loops 14/15
        # are frozen.  Detection: measured A flow < 20 % of its setpoint for
        # 3 min (180 consecutive samples).
        self.a_lost = False
        self._a_low = 0
        self.Fp = 100.0
        self.Eadj = self.eadj0
        self.u18 = 0.0
        self.log = {}

    # ------------------------------------------------------------------
    def calculate(self, xmeas: np.ndarray, xmv: np.ndarray, step: int) -> np.ndarray:
        x = xmeas
        s = self.sp
        out = xmv.copy()

        # Operator setpoint rate limits (Ricker: 30 %/day production, 50 %G/day)
        dp = s.production - self.prod_sp
        self.prod_sp += float(np.clip(dp, -self.PROD_RATE_LIMIT * TS, self.PROD_RATE_LIMIT * TS))
        dg = s.pct_G - self.g_sp
        self.g_sp += float(np.clip(dg, -self.PCTG_RATE_LIMIT * TS, self.PCTG_RATE_LIMIT * TS))

        # Loop 18: high reactor pressure override (output <= 0, cuts Fp)
        if self.use_overrides:
            self.u18 = self._override18(s.p_max, x[6])
        # Loop 8: production rate trim.  Override anti-windup: while the
        # pressure override is cutting Fp (u18 < 0) loop 8 is frozen, so the
        # two loops do not fight (in Ricker's archived IDV(6) run u8 stays
        # within +-0.4 while u18 = -8.7).
        if self.u18 < 0.0:
            self.L8.e_old = self.prod_sp - x[16]
            u8 = self.L8.out
        else:
            u8 = self.L8.step(self.prod_sp, x[16])
        self.Fp = max(self.FP_PER_M3H * self.prod_sp + u8 + self.u18, 1.0)

        # Inventory and pressure loops (outputs are ratios / cascade setpoints)
        self.r[7] = self.L9.step(s.strip_level, x[14])
        sep_sp = x[14] if self.variant == "ricker1996" else s.sep_level
        self.r[6] = self.L10.step(sep_sp, x[11])
        sepT_sp = self.L11.step(s.reactor_level, x[7])
        self.r[5] = self.L12.step(s.pressure, x[6])

        # Loop 13: %G feedback (Eadj) + feedforward (r2, r3)
        self.Eadj = self.L13.step(self.g_sp, x[39])
        self.r[2] = np.polyval(P2, self.g_sp) + self.b2 - 32.0 * self.Eadj / self.Fp
        self.r[3] = np.polyval(P3, self.g_sp) + self.b3 + 46.0 * self.Eadj / self.Fp

        # A-feed-loss detection (see __init__)
        if self.use_overrides and not self.a_lost:
            self._a_low = self._a_low + 1 if x[0] < 0.2 * self.r[1] * self.Fp else 0
            if self._a_low >= 180:
                self.a_lost = True
                self.r[4] += self.r[1] / 0.485
                self.r[1] = 0.0

        # Loops 14/15: reactor-feed composition, every 0.1 h (360 steps)
        if step % 360 == 0 and not self.a_lost:
            yac = x[22] + x[24]
            ya = 100.0 * x[22] / yac
            self._ratio_trim(ya, yac)

        # Loops 1-7: flow controllers.  Feeds (loops 1-4): setpoint = r_i*Fp.
        # Purge, separator and stripper flows (loops 5-7): setpoint =
        # r_i*(Fp - u8), i.e. without the production-loop trim, exactly as in
        # Ricker's archived 1996 implementation (IDVs/format.txt, r.dat 26-28).
        fp_out = self.Fp - u8 if self.variant == "ricker1996" else self.Fp
        for name, (pi, im, rk, iv) in self.flow.items():
            if name == "A" and self.a_lost:
                out[iv] = pi.out            # A flow loop frozen (no A supply)
                continue
            base = self.Fp if rk <= 4 else fp_out
            out[iv] = pi.step(self.r[rk] * base, x[im])

        # Loops 16/17: temperatures
        out[9] = self.L16.step(s.reactor_T, x[8])
        out[10] = self.L17.step(sepT_sp, x[10])

        # Loop 19: recycle valve override when condenser valve > threshold
        rec = s.recycle_valve
        if self.use_overrides:
            rec = rec + min(0.0, -2.0 * (out[10] - s.condenser_valve_max))
        out[4] = float(np.clip(rec, 0, 100))
        out[8] = s.steam_valve
        out[11] = s.agitator

        self.log = dict(Fp=self.Fp, u8=u8, u18=self.u18, Eadj=self.Eadj,
                        prod_sp=self.prod_sp, pctG_sp=self.g_sp, sepT_sp=sepT_sp,
                        P_sp=s.pressure, r1=self.r[1], r2=self.r[2], r3=self.r[3],
                        r4=self.r[4], r5=self.r[5], r6=self.r[6], r7=self.r[7],
                        a_feed_lost=float(self.a_lost))
        return out

    def _override18(self, p_max: float, p: float) -> float:
        """Loop 18. PI on e = Pmax - P with output clamped to [-60, 0].
        The proportional increment uses min(e, 0), so measurement noise while
        P is well below Pmax does not cut production. The integral term uses
        the full error, so the output returns to 0 once P falls below Pmax."""
        pi = self.L18
        e = p_max - p
        ec = min(e, 0.0)
        if pi.e_old is None:
            pi.e_old = ec
        du = pi.kc * ((ec - pi.e_old) + pi.ts / pi.ti * e)
        pi.e_old = ec
        pi.out = float(np.clip(pi.out + du, pi.lo, pi.hi))
        return pi.out

    def _ratio_trim(self, ya: float, yac: float) -> None:
        """Ricker's 'Ratio trimming' block: r1 += dL14, r4 += dL15 - dL14."""
        before14, before15 = self.L14.out, self.L15.out
        self.L14.step(self.sp.yA, ya)
        self.L15.step(self.sp.yAC, yac)
        d14 = self.L14.out - before14
        d15 = self.L15.out - before15
        self.r[1] = max(self.r[1] + d14, 0.0)
        self.r[4] = max(self.r[4] + d15 - d14, 0.0)
