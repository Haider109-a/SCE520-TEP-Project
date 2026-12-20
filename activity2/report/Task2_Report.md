TITLE: Activity 2 – Plantwide Decentralized Control of the Tennessee Eastman Process
SUBTITLE: SCE 520 Intelligent Process Control (Term 261) – Combined TEP project report, Part 2
SUBTITLE: Student: [NAME] – ID: [STUDENT ID] – GitHub: [REPOSITORY LINK]

# 1. Objective and summary

The objective was to understand, reproduce and evaluate the plantwide decentralized control structure that Ricker (1996) proposed for the Tennessee Eastman (TE) challenge process of Downs and Vogel (1993).

**What was done.**

- Ricker's 19-loop structure was implemented on the course simulator (jkitchin/tennessee-eastman-profbraatz, Python backend). The parameters were not guessed or re-tuned by trial and error. They were taken from two primary sources published by Ricker himself:
  - his Simulink implementation of the strategy (`MultiLoop_mode1.mdl`, `MultiLoop_mode3.mdl`), which was parsed block by block;
  - his archived closed-loop runs of the 1996 strategy for disturbances IDV(1)–IDV(15). From these, four implementation details that differ from the Simulink file, and the one tuning that differs, were *identified* by regression.
- The simulation programme was run with the same protocol as Ricker's archive (Downs & Vogel base case, 50 h, change at t = 1 h):
  - 71 runs of 50 h;
  - normal operation, three Downs & Vogel setpoint changes, and all 20 disturbances plus the recommended IDV(12)+IDV(15) combination;
  - up to three random seeds for the Ricker structure;
  - the simulator's built-in multi-loop controller as a reference.
- Performance was evaluated against the Downs & Vogel objectives and constraints, and compared trajectory-by-trajectory with Ricker's own archived results.

**Key findings.**

- **No shutdowns.** The Ricker structure kept the plant running in every test: normal operation, IDV(1)–IDV(20), IDV(12)+IDV(15) and the three setpoint changes. The built-in reference controller shut down under IDV(6) after 7.0 h (reactor pressure 3000 kPa).
- **Agreement with Ricker's own results.** For IDV(1)–IDV(15) the reproduction matches Ricker's archived runs closely. Examples (this work vs archive):
  - production deviation std 0.19 vs 0.19 m³/h for IDV(1);
  - 0.73 vs 0.73 m³/h for IDV(6);
  - 0.24 vs 0.24 m³/h for IDV(13);
  - maximum pressure under IDV(6) 2958 vs 2961 kPa;
  - operating cost under IDV(6) 338 vs 337 $/h.
- **Normal operation, compared with the built-in controller:**
  - production variability is 5 times lower (std 0.12 vs 0.61 m³/h);
  - pressure variability is 10 times lower (0.9 vs 9.5 kPa);
  - A+C feed-valve travel is 16 times lower (0.20 vs 3.1 %/h);
  - cost is the same (170.5 $/h).
- **Constraints.** Production stayed within ±5 % and G within ±5 mol % for 100 % of the time in every case except IDV(6). There, production is deliberately cut by about 9 % by the pressure override, which holds the reactor at its 2950 kPa limit.
- **Setpoint changes.** All three applicable Downs & Vogel changes were tracked without upsetting production:
  - production −15 % settled in 11.7 h, following the 30 %/day ramp;
  - product mix in 13.3 h;
  - pressure −60 kPa in 2.2 h.
- **Implementation detail matters.** With the parameters of Ricker's later Simulink file instead of his 1996 settings, the stripper level swings between 21 % and 90 % under IDV(1), against 35–68 % with the 1996 settings.

# 2. Background: the TE challenge problem and Ricker's design

## 2.1 The TE challenge problem (Downs and Vogel, 1993)

**The plant.** The TE process has five units: an exothermic two-phase reactor, a partial condenser, a vapour–liquid separator, a recycle compressor and a reboiled stripper. Four gaseous feeds (A, D, E and A+C, with inert B) produce two liquid products and one by-product:

- A + C + D → G
- A + C + E → H
- side reactions give F.

**Variables.** There are 41 measurements (22 continuous XMEAS, plus 19 analyser compositions sampled every 0.1 h or 0.25 h with equal dead time) and 12 manipulated variables (XMV 1–12). The open-loop process is unstable: with constant valves the reactor pressure reaches the 3000 kPa shutdown limit within hours.

**Objectives** (Downs and Vogel, "Control objectives" section and Tables 6–9):

1. **Hold the process variables at their desired values.**
2. **Respect the operating constraints** (Table 6):
   - reactor pressure below 2895 kPa (shutdown at 3000 kPa);
   - reactor level 50–100 %;
   - separator and stripper levels 30–100 %;
   - reactor temperature below 150 °C.
3. **Minimise production and quality variability.** Production should stay within ±5 % and product G within ±5 mol %, particularly at frequencies of 6–16 h⁻¹.
4. **Minimise movement of the gas-feed valves.** Streams 1, 2 and especially stream 4 have little upstream holdup.
5. **Recover quickly and smoothly** from disturbances, production-rate changes and product-mix changes.

**Recommended tests.** Downs and Vogel recommend the base case (Mode 1) with:

- the four setpoint changes of Table 7:
  - production −15 %;
  - product mix 50G/50H → 40G/60H by mass;
  - reactor pressure −60 kPa;
  - purge B +2 %;
- the load disturbances IDV(1), IDV(4), IDV(8) and IDV(12)+IDV(15).

**Operating cost.** Economics are judged with the operating cost of Table 9, which is 170.6 $/h at the base case. The implementation in `src/simulate.py` reproduces 170.6 $/h at t = 0.

## 2.2 Plantwide control literature

**Why this problem is hard.** The TE problem became the standard test bed for plantwide control because it has:

- recycle;
- many more measurements than manipulated variables;
- composition analysers with large delays;
- strongly coupled inventories.

**Main approaches.**

- *Multi-loop designs based on heuristics or RGA screening:*
  - McAvoy and Ye (1994);
  - Lyman and Georgakis (1995), whose structure underlies the Braatz-group closed-loop code `temain_mod.f` that is built into the course simulator;
  - Ricker (1996).
- *Centralised nonlinear MPC:* Ricker and Lee (1995).
- *Economically oriented "self-optimising" variable selection:* Larsson et al. (2001).
- *Throughput-manipulator placement:* Price, Lyman and Georgakis (1994) showed that the location of the throughput manipulator largely determines how disturbances propagate through the inventory loops.

**Ricker's motivation.** Ricker (1995) first computed the economically optimal steady states of the six operating modes and found that:

- the optimum lies on several constraints, for example the reactor pressure limit and saturated valves;
- the active set changes between modes.

His 1996 paper then asked whether a *decentralized* structure could achieve this economics while handling the constraint changes that his own nonlinear MPC had struggled with.

## 2.3 Ricker's design procedure

Ricker designed the structure from the inside out, in an order set by the economic and operational importance of each objective:

1. **Throughput manipulator.** Production is not set by one valve. A *production index* Fp sets every feed and every inventory outflow in proportion:

   SP_i = r_i · Fp ,   i = 1 … 7

   A production change then moves the whole plant consistently, and the inventory loops only trim the ratios r_i.
2. **Inventories.**
   - The stripper and separator levels adjust the ratios of their outflows, r7 and r6. The separator level is controlled *relative to the stripper level*.
   - Reactor level is controlled through the separator temperature (condenser duty), which sets how much condensable material is recycled.
   - Reactor pressure is controlled with the purge ratio r5. This also self-regulates the inert B inventory.
3. **Product quality.**
   - %G in the product is controlled by trading the D feed against the E feed: a feedforward map from the %G setpoint (polynomials P2, P3) plus a slow feedback trim Eadj.
   - The A and A+C contents of the reactor feed (yA, yAC) are controlled with the A and A+C feeds. Both are analyser-based and sampled every 0.1 h.
4. **Remaining degrees of freedom.**
   - Reactor temperature is held by the reactor coolant.
   - The recycle valve, the steam valve and the agitator are held constant. Ricker's economic study puts recycle and steam at 0 % and the agitator at maximum. At the base case they are kept at their base values.
5. **Overrides for constraints.**
   - When reactor pressure exceeds Pmax = 2950 kPa, loop 18 reduces Fp, giving up production to protect the shutdown limit.
   - When the condenser coolant valve approaches saturation, loop 19 closes the recycle valve, which keeps reactor-level control alive.
   - When the A feed is lost (IDV 6), the lost A is supplied through stream 4 and the yA/yAC loops are suspended.

# 3. Controlled, manipulated and disturbance variables and loop pairing

**Manipulated variables (12).**

- XMV 1 D feed
- XMV 2 E feed
- XMV 3 A feed
- XMV 4 A+C feed
- XMV 5 compressor recycle valve
- XMV 6 purge valve
- XMV 7 separator liquid flow
- XMV 8 stripper product flow
- XMV 9 stripper steam valve
- XMV 10 reactor coolant
- XMV 11 condenser coolant
- XMV 12 agitator

Ricker uses nine of them in loops and holds three constant: XMV 5, which is used only by override 19, XMV 9 and XMV 12.

**Controlled variables.**

- *Primary (setpoints chosen a priori):*
  - production rate (XMEAS 17);
  - mol % G in product (XMEAS 40);
  - reactor pressure (XMEAS 7);
  - reactor, separator and stripper levels (XMEAS 8, 12, 15).
- *Secondary (set for economics or stability):*
  - reactor temperature (XMEAS 9);
  - yA = 100·x23/(x23+x25) and yAC = x23+x25, computed from the reactor-feed analysis (XMEAS 23, 25);
  - separator temperature (XMEAS 11).
- *Inner flow loops:* XMEAS 1, 2, 3, 4, 10, 14 and 17.
- *Constraint variables:*
  - reactor pressure, against 2895 kPa (normal) and 3000 kPa (shutdown);
  - the three levels;
  - reactor temperature;
  - condenser-valve position.

**Disturbance variables.**

- IDV(1)–IDV(20) of Downs and Vogel (Table 8):
  - feed composition and temperature steps (1–5);
  - A-feed loss (6);
  - C-header pressure loss (7);
  - random variations (8–12);
  - kinetics drift (13);
  - sticking valves (14, 15);
  - five unknown disturbances (16–20).
- Measurement noise and the analyser sampling and dead time act as additional disturbances.

**Table 1 – Ricker's loops as implemented.**

- **Source** codes the origin of each parameter:
  - S = Ricker's Simulink file;
  - I = identified from Ricker's archived 1996 runs (Section 4.2);
  - O = own choice where Ricker's value could not be recovered.
- PI parameters are Kc (output units per CV unit) and Ti.
- All PI controllers are velocity-form with output clamping, as in Ricker's library block.

| Loop | Controlled variable | Manipulated variable / output | Kc | Ti | Period | Source |
|---|---|---|---|---|---|---|
| 1 | A feed, XMEAS 1 (SP = r1·Fp) | XMV 3 | 0.01 | 0.06 s | 1 s | S |
| 2 | D feed, XMEAS 2 (SP = r2·Fp) | XMV 1 | 1.6e-6 | 0.06 s | 1 s | S |
| 3 | E feed, XMEAS 3 (SP = r3·Fp) | XMV 2 | 1.8e-6 | 0.06 s | 1 s | S |
| 4 | A+C feed, XMEAS 4 (SP = r4·Fp) | XMV 4 | 0.003 | 0.06 s | 1 s | S |
| 5 | Purge, XMEAS 10 (SP = r5·(Fp−u8)) | XMV 6 | 0.01 | 0.06 s | 1 s | S, I |
| 6 | Separator underflow, XMEAS 14 (SP = r6·(Fp−u8)) | XMV 7 | 4e-4 | 0.06 s | 1 s | S, I |
| 7 | Stripper underflow = production, XMEAS 17 (SP = r7·(Fp−u8)) | XMV 8 | 4e-4 | 0.06 s | 1 s | S, I |
| 8 | Production rate, XMEAS 17 | Fp trim u8 (±30) | 1.7 | 366 min | 1 s | I (Simulink: 3.2, 120 min) |
| 9 | Stripper level, XMEAS 15 | r7 | −2e-4 | 200 min | 1 s | S, I |
| 10 | Separator level, XMEAS 12 (SP = stripper level) | r6 | −1e-3 | 200 min | 1 s | S, I |
| 11 | Reactor level, XMEAS 8 | separator-temperature setpoint | 0.8 | 60 min | 1 s | S |
| 12 | Reactor pressure, XMEAS 7 | r5, limited to [0, 0.02] | −1e-4 | 20 min | 1 s | S, I |
| 13 | Mol % G, XMEAS 40 | Eadj (with feedforward → r2, r3) | −0.4 | 100 min | 1 s | S, I |
| 14 | yA (reactor feed) | r1 (r4 −= Δr1) | 2e-4 | 60 min | 0.1 h | S, I |
| 15 | yAC (reactor feed) | r1 + r4 | 3e-4 | 120 min | 0.1 h | S, I |
| 16 | Reactor temperature, XMEAS 9 | XMV 10 | −8 | 7.5 min | 1 s | S |
| 17 | Separator temperature, XMEAS 11 | XMV 11 | −4 | 15 min | 1 s | S |
| 18 | Reactor pressure > Pmax = 2950 kPa (override) | u18 ≤ 0 added to Fp | 0.3 | 2.4 h | 1 s | I (Kc/Ti), O (Kc) |
| 19 | Condenser valve > 90 % (override) | recycle valve: XMV 5 − 2·(XMV 11 − 90) | P only, 2 | – | 1 s | S (Mode 3 file) |
| – | A-feed loss (A flow < 20 % of SP for 3 min) | r1 → 0, r4 += r1/0.485, loops 14/15 frozen | – | – | – | I (logic), O (detection rule) |

**Rate limits and feedforward.**

- Operator setpoint rate limits:
  - production at 30 % per day (0.287 m³/h per h);
  - %G at 50 mol % per day.
- Feedforward polynomials (Ricker's Simulink):

  r2 = P2(%G_sp) − 32·Eadj/Fp ,   r3 = P3(%G_sp) + 46·Eadj/Fp

  with P2(g) = 1.5192e-3 g² + 0.59446 g + 0.2769 and P3(g) = −1.1377e-3 g² − 0.80893 g + 91.06.

![Fig. 1 – Ricker's plantwide control structure as implemented, drawn as a layered signal-flow diagram. Operator setpoints feed the slow production, inventory and quality loops. These set the production index Fp and the ratios r1–r7, which become setpoints of the fast flow loops. Overrides (pink) act on Fp and on the recycle valve.](../figures/fig1_ricker_structure.png)

# 4. Implementation

## 4.1 Simulator and code

**Simulator.** The course simulator was used: jkitchin/tennessee-eastman-profbraatz v2.5, Python backend. It is the same one used in Activity 1.

- The plant is integrated with explicit Euler steps of 1 s.
- `src/ricker_control.py` is called before every step. It reads the 41 measurements, including noise and analyser delays, and returns the 12 valve positions.
- `src/simulate.py` drives the process object directly. It:
  - applies the disturbance or setpoint change at t = 1 h;
  - logs every 3 min;
  - computes the Downs & Vogel operating cost;
  - stops at a safety shutdown.

**Controller timing.** Ricker's Simulink model used a fixed step of 0.0005 h (1.8 s) for the plant and the basic controllers. Here all basic loops run every 1 s. With velocity-form PI controllers this is equivalent, because Kc and Ti are defined in continuous time. Loops 14 and 15 run every 0.1 h, as in Ricker's model, and are synchronised with the analyser updates.

**Reference controller.** The simulator's built-in controller (`tep.controllers.DecentralizedController`) is the multi-loop scheme of `temain_mod.f`. It was run on the same scenarios and the same first random seed. It is *not* Ricker's structure:

- the feeds have fixed flow setpoints trimmed by reactor-feed composition loops;
- reactor level is controlled with the A+C feed;
- the purge is set by %B in the purge gas;
- there is no production-rate loop and no reactor-pressure setpoint.

It is used only as a reference point.

## 4.2 Where Ricker's parameters came from

**First source: Ricker's Simulink file.** Ricker distributes a Simulink implementation of the strategy:

- `temex.zip` from his University of Washington page contains `MultiLoop_mode1.mdl` and `MultiLoop_mode3.mdl`;
- the `.mdl` files are text, and `src/parse_simulink_mdl.py` dumps every block, gain, limit, sampling time, polynomial and Goto/From connection (`reference/ricker_simulink_*_blocks.txt`);
- this gave the complete signal flow and all parameters of loops 1–17, the feedforward polynomials and the rate limits;
- override 19 came from the Mode 3 file.

The Mode 1 file is set up for Ricker's *optimised* Mode 1 operating point (P = 2800 kPa, reactor level 65 %, T = 122.9 °C, recycle and steam valves closed, agitator 100 %), and the README states that it contains no overrides.

**Second source: Ricker's archived 1996 runs.** The same page archives the closed-loop responses of "the decentralized strategy from Ricker's 1996 J. Proc. Cont. paper" to IDV(1)–IDV(15) (`reference/ricker_archive`):

- every run starts at the Downs & Vogel base case, disturbs at t = 1 h and lasts 50 h;
- it logs the 41 measurements, 12 valves and 36 internal controller signals every 10 min, including setpoints, the ratios r1–r7, Fp, u8, u18 and Eadj.

**Identification.** A velocity-form PI loop satisfies, in position form,

$$ u_k = Kc·e_k + (Kc/Ti)·Σ e_j·Δt + c

so Kc and Ti can be estimated by linear regression of each logged controller output on its error and integrated error. `src/identify_ricker_tunings.py` does this:

- the runs are pooled, with IDV(6) excluded because its loops are switched;
- e_k is instrumented with (e_{k−1}+e_{k+1})/2, so measurement noise does not bias Kc.

The results are in Table 2.

**Table 2 – PI tunings identified from Ricker's archived runs versus his Simulink file.**

| Loop | Description | Kc identified | Ti identified (min) | Kc Simulink | Ti Simulink (min) |
|---|---|---|---|---|---|
| 8 | production rate → Fp trim u8 | 1.71 | 366 | 3.2 | 120 |
| 9 | stripper level → r7 | −1.96e-4 | 198 | −2e-4 | 200 |
| 10 | separator level (SP = stripper level) → r6 | −9.76e-4 | 207 | −1e-3 | 200 |
| 13 | %G in product → Eadj | −0.424 | 121 | −0.4 | 100 |
| 14 | yA → r1 | 1.89e-4 | 96 | 2e-4 | 60 |
| 15 | yAC → r1 + r4 | 2.96e-4 | 129 | 3e-4 | 120 |
| 18 | pressure override → Fp (integral rate Kc/Ti) | 0.122 per kPa·h | – | not in file | – |

**What the identification showed.**

- *Loops 9, 10, 13 and 15:* recovered to within a few per cent. This confirms both the method and the Simulink parameters.
- *Loop 14:* Ti comes out longer (96 min against 60 min). This is a bias of sampling a 0.1 h loop with 10-min data. Kc agrees.
- *Loop 8:* the archived 1996 strategy used a much gentler production loop (Kc ≈ 1.7, Ti ≈ 366 min) than the Simulink file (3.2, 120 min).

**Structural details of the archived implementation.** Four details differ from the Simulink file. All are confirmed by exact relations in the archived signals:

1. **Outlet flows use (Fp − u8).** The purge, separator and stripper flow setpoints equal r_i·(Fp − u8), with a maximum mismatch of 2·10⁻⁴; r_i·Fp gives mismatches of up to 0.37. The production-loop trim u8 therefore acts only on the feeds.
2. **Separator-level setpoint.** It is the measured stripper level (correlation 0.99 in IDV 1), not a constant.
3. **Purge-ratio clamp.** The purge ratio r5 is limited to [0, 0.02].
4. **A-feed-loss logic.** At the loss of the A feed (IDV 6):
   - r1 is set to 0 within one sample;
   - r4 increases by 1.98·r1, which compensates the lost A with stream 4, about 50 % A;
   - r1 and r4 stay frozen afterwards.

   The override-loop integral rate (0.12 Fp per kPa·h) was also measured on this run.

**Variants implemented.** Both parameter sets are available in the controller (`variant="ricker1996"`, the default, or `"simulink2002"`). A first implementation that used the Simulink file alone kept the plant running under IDV(1), but the stripper level oscillated between about 10 % and 90 %. Under IDV(6) it shut down at 10.9 h, whereas Ricker's archive survives with levels of 36–66 %. That first version lacked the A-feed-loss logic and the outlet-flow detail. Once the full logic of Section 4.3 was in place, both parameter sets survive. Section 6.5 compares them.

## 4.3 Differences from Ricker's original implementation

Following the assignment, every difference is listed here:

1. **Simulator.** Python port of the TE model with its own random-number sequence, rather than Ricker's Fortran/MEX code. Absolute trajectories therefore differ even for identical control laws.
2. **Controller period.** 1 s for the basic loops instead of 1.8 s (continuous-time-equivalent PI tuning). Loops 14 and 15 stay at 0.1 h.
3. **Feedforward bias.** Ricker's %G feedforward polynomials were fitted at his optimised Mode 1 (P = 2800 kPa). At the Downs & Vogel base case they under-predict the E feed by 1.7 %. A constant offset was added to each polynomial so that the feedforward reproduces the base-case D and E flows with Eadj = 0 (bumpless start). Without it the initial Eadj transient upset the levels.
4. **Production loop (8).** Kc = 1.7 and Ti = 366 min were identified from the 1996 archive. They are not printed in the Simulink file, which has 3.2 and 120 min.
5. **Override 18.** The integral rate of 0.125 Fp per kPa·h is Ricker's, identified from IDV(6). The proportional gain (0.3 Fp/kPa) is our own, because it cannot be identified from 10-min data. The proportional part acts only on the pressure excess above Pmax, so measurement noise does not cut production while P is far below the limit.
6. **Override 19.** Taken from Ricker's Mode 3 file, with a 90 % threshold and proportional gain 2. The archive lists the condenser-valve limits as 5–95 %, but it never activates at the base case.
7. **A-feed-loss detection rule.** The response (r1 → 0, r4 += r1/0.485, loops 14/15 frozen) is Ricker's. The detection rule (A flow below 20 % of its setpoint for 3 min) is our own; Ricker's rule is not documented in the data.
8. **Anti-windup between loop 8 and override 18.** While the pressure override is active (u18 < 0), the production loop is frozen: its output u8 is held and its error memory is updated. Ricker's IDV(6) archive shows the same behaviour, with u8 staying within ±0.4 while u18 = −8.7, but the mechanism is not documented. Without it, loop 8 wound up against the override and the plant shut down after about 45 h of IDV(6).
9. **Feed-maximum logic and other modes.** Ricker's feed-maximum logic for operation at maximum production (Modes 4–6) was not implemented, and only Mode 1 was studied. The feeds never saturate in the base-case tests.
10. **Purge B setpoint change (D&V Table 7, test 4).** This test is not applicable. Ricker's structure deliberately has no %B loop, because the purge is used for pressure and %B settles by itself. The other three setpoint tests were run.

# 5. Simulation programme

**Common protocol.** All runs follow the same protocol as Ricker's archive:

- start at the Downs & Vogel base case (Mode 1, 170.6 $/h);
- 50 h simulated;
- change applied at t = 1 h;
- logged every 3 min;
- random seeds 52026101, 52026203 and 52026307, identical across scenarios (common random numbers).

**Table 3 – Simulation programme (71 runs, `data/*.csv.gz`, `data/metadata.json`).**

| Group | Scenarios | Ricker structure | Built-in controller | Ricker, Simulink-2002 parameters |
|---|---|---|---|---|
| Normal operation | no disturbance | 3 seeds | 1 seed | – |
| Setpoint changes (D&V Table 7) | production −15 % (22.95 → 19.51 m³/h); product mix 50G/50H → 40G/60H (%G 53.72 → 43.87 mol %); reactor pressure 2705 → 2645 kPa | 1 seed each | not applicable (no production or pressure setpoint) | – |
| Disturbances | IDV(1)–IDV(20) one at a time, and IDV(12)+IDV(15) | 3 seeds for IDV 1–17, 2 for IDV 18, 1 for IDV 19, 20 and 12+15 | 1 seed for IDV 1, 4, 6, 8, 13 and 12+15 | 1 seed for IDV 1 and 6 |

The programme was reduced from an initially planned 102 runs to fit the available computing time (about 8 s of computation per simulated hour). The cases cut were the extra seeds of the less important disturbances and setpoint tests, and the built-in reference runs for disturbances that Downs & Vogel do not recommend.

**Performance measures**, computed after the change (t ≥ 1 h):

- **Production:** standard deviation of the deviation from the (ramp-limited) setpoint, and the share of time within ±5 %.
- **Product G:** deviation standard deviation, maximum deviation, and share of time within ±5 mol %.
- **Reactor pressure:** maximum and minimum, and hours above 2895 kPa.
- **Levels:** minimum and maximum, and hours outside the Table 6 limits.
- **Reactor temperature:** maximum deviation.
- **Valve movement:** feed-valve standard deviation and XMV 4 travel.
- **Economics:** mean operating cost.
- **Shutdowns.**
- **Setpoint tests:** settling time. This is the time after which the 1-h moving average stays within ±2 % (production), ±1 mol % (%G) or ±10 kPa (pressure) of the new setpoint.

# 6. Results

All numbers below are in `results/` (`metrics_all_runs.csv`, `metrics_summary.csv`, `results_tables.md`). They are computed for t ≥ 1 h.

## 6.1 Normal operation

**Table 4 – Normal operation, 50 h from the base case (Ricker structure: mean of 3 seeds; built-in controller: seed 1).**

| Measure | Ricker structure (this work) | Simulator built-in controller |
|---|---|---|
| Production deviation, std (m³/h) | 0.116 | 0.608 |
| Time with production within ±5 % (%) | 100 | 94.5 |
| %G deviation, std (mol %) | 0.50 | 0.54 |
| Reactor pressure, std (kPa) | 0.92 | 9.54 |
| Reactor temperature, max deviation (°C) | 0.04 | 0.07 |
| Feed-valve position, std (%) | 0.21 | 1.41 |
| A+C feed valve (XMV 4) travel (%/h) | 0.20 | 3.11 |
| Operating cost, mean ($/h) | 170.5 | 171.0 |

**Production and pressure.** Both controllers keep the plant at the base case, but in different ways (Fig. 2). The Ricker structure holds production and reactor pressure tightly: pressure stays within about ±3 kPa. The built-in controller has no production or pressure setpoint, so production follows the noise of the stripper flow loop and pressure drifts by ±25 kPa.

**Quality and cost.** The %G variability is almost the same with both controllers. It is dominated by the analyser noise and sampling, not by the controller. The operating cost is also the same.

**Valve movement.** The Ricker structure moves the gas-feed valves far less, which is objective 4 of Downs & Vogel. The ratio scheme changes the A+C feed only through the slow yAC loop.

![Fig. 2 – Normal operation from the base case, seed 1: Ricker structure (blue) and the simulator's built-in controller (orange).](../figures/fig2_normal_operation.png)

## 6.2 Setpoint changes

**Table 5 – Downs & Vogel setpoint changes (Ricker structure, seed 1, change at t = 1 h).**

| Test | New setpoint | Settling time (h) | Production within ±5 % (%) | %G max deviation (mol %) | Reactor pressure min / max (kPa) | Cost: start → peak → last 10 h ($/h) | Shutdown |
|---|---|---|---|---|---|---|---|
| Production −15 % | 19.51 m³/h | 11.7 | 100 | 1.6 | 2700 / 2710 | 169 → 170 → 136 | no |
| Product mix 50G/50H → 40G/60H | 43.87 mol % G | 13.3 | 100 | 4.2 (tracking) | 2696 / 2714 | 169 → 346 → 207 | no |
| Reactor pressure −60 kPa | 2645 kPa | 2.2 | 100 | 1.3 | 2624 / 2705 | 169 → 331 → 189 | no |

**Production −15 %.** Production follows the 30 %/day operator ramp almost exactly (Fig. 3), so the settling time is set by the ramp, not by the loops. %G and pressure are hardly disturbed. Cost falls in proportion to production.

**Product mix.** The %G feedforward moves the D/E split along the 50 mol %/day ramp. The feedback trim removes a small undershoot of about 1–1.5 mol % within about 10 h. Production dips by at most about 0.6 m³/h, which is within the ±5 % target. The cost peak is caused by the purge rising while the reactor composition changes. In the new steady state the cost settles at 207 $/h, because more of the expensive E feed is used.

**Pressure −60 kPa.** The purge loop reaches the new pressure in about 2 h, with a 21 kPa undershoot. The short cost peak is the extra purge needed to lower the inventory. The cost then settles at 189 $/h: at a lower pressure, more purge is needed per unit of product.

![Fig. 3 – Downs & Vogel setpoint changes with the Ricker structure (seed 1). Dashed: ramp-limited setpoint.](../figures/fig3_setpoint_changes.png)

## 6.3 Disturbance rejection

**Table 6 – Disturbance rejection.**

- R = this work, Ricker structure, mean of seeds.
- A = Ricker's archived 1996 run.
- B = built-in controller, seed 1.
- Production and G are given as deviation standard deviations.
- "–" = not run or not in the archive.

| Case | Shutdowns R / A / B | Production std R / A / B (m³/h) | G std R / A / B (mol %) | Pmax R / A / B (kPa) | Cost R / A / B ($/h) |
|---|---|---|---|---|---|
| IDV(1) A/C ratio step | 0/3 · 0/1 · 0/1 | 0.19 / 0.19 / 0.61 | 0.70 / 0.63 / 0.55 | 2756 / 2747 / 2836 | 172 / 171 / 166 |
| IDV(2) B composition step | 0/3 · 0/1 · – | 0.14 / 0.16 / – | 0.52 / 0.47 / – | 2711 / 2712 / – | 268 / 267 / – |
| IDV(4) reactor cooling-water step | 0/3 · 0/1 · 0/1 | 0.12 / 0.13 / 0.61 | 0.50 / 0.46 / 0.54 | 2708 / 2709 / 2735 | 171 / 170 / 171 |
| IDV(6) A-feed loss | 0/3 · 0/1 · **1/1 (7.0 h)** | 0.73 / 0.73 / 0.59 | 0.55 / 0.48 / 0.64 | 2958 / 2961 / 3000 | 338 / 337 / – |
| IDV(7) C-header pressure loss | 0/3 · 0/1 · – | 0.12 / 0.13 / – | 0.50 / 0.46 / – | 2716 / 2718 / – | 171 / 170 / – |
| IDV(8) A, B, C feed random variation | 0/3 · 0/1 · 0/1 | 0.19 / 0.22 / 0.64 | 0.79 / 0.85 / 0.59 | 2730 / 2745 / 2859 | 175 / 180 / 173 |
| IDV(11) reactor cooling-water random | 0/3 · 0/1 · – | 0.12 / 0.13 / – | 0.51 / 0.46 / – | 2724 / 2721 / – | 171 / 170 / – |
| IDV(13) kinetics drift | 0/3 · 0/1 · 0/1 | 0.24 / 0.24 / 0.63 | 0.84 / 0.83 / 0.73 | 2818 / 2787 / **2912** | 182 / 173 / 173 |
| IDV(12)+IDV(15) | 0/1 · – · 0/1 | 0.12 / – / 0.87 | 0.53 / – / 0.60 | 2716 / – / **2938** | 171 / – / 172 |
| Other IDVs (3, 5, 9, 10, 12, 14–20) | none | 0.11–0.15 | 0.47–0.53 | 2708–2726 | 170–171 |

**No shutdowns.** The Ricker structure survives every disturbance with every seed (Fig. 4).

**Benign disturbances.** About half of the disturbances (IDV 3, 4, 5, 9, 10, 12, 14–16, 18, 20) leave production and %G as variable as in normal operation.

**Severe disturbances.** These are IDV(1), (8) and (13), the feed-composition, random-feed and kinetics-drift disturbances.

- They raise production variability to only 0.19–0.24 m³/h, against 0.61–0.64 m³/h for the built-in controller.
- They raise %G variability to 0.7–0.84 mol %. Here the built-in controller is somewhat better (0.55–0.73 mol %), because its feed-composition loops act more directly on the reactor feed.
- The reactor pressure stays below 2895 kPa, which the built-in controller exceeds under IDV(13) and IDV(12)+IDV(15).

**IDV(6), A-feed loss.** This is the most severe case.

- The A-feed-loss logic switches the A supply to stream 4.
- The pressure rises to the 2950 kPa override limit after about 10 h. Override 18 then cuts the production index, and production settles about 9 % below its setpoint (Fig. 5).
- The plant runs at this reduced rate for the remaining 40 h: 42 h above 2895 kPa, but well below the 3000 kPa shutdown limit.
- This is exactly the behaviour of Ricker's archive (Pmax 2961 kPa, production std 0.73 m³/h).
- The built-in controller has no such override and shuts down after 7 h.

**Downs & Vogel constraints (Table 6 of their paper).** Across all disturbance runs:

- %G stayed within ±5 mol % 100 % of the time;
- production stayed within ±5 % 100 % of the time, except IDV(6), where the cut is intended;
- reactor temperature never deviated by more than 1.9 °C (IDV 17);
- the reactor level stayed within 71–79 %;
- separator and stripper levels left the 30–100 % band only once, briefly: 0.1 h in one IDV(13) run, with a minimum of about 30 %;
- reactor pressure exceeded 2895 kPa only under IDV(6), held below 3000 kPa by design.

![Fig. 4 – Disturbance summary: this work (blue, mean and range of seeds), Ricker's archived 1996 runs (green) and the built-in controller (orange; × = shutdown).](../figures/fig4_disturbance_summary.png)

## 6.4 Comparison with Ricker's archived results

**Same protocol.** Ricker's archive gives the trajectories of his own implementation for IDV(1)–IDV(15) with the same protocol: base case, onset at 1 h, 50 h.

**Close agreement.** Table 6 and Fig. 4 show that the reproduction matches the archive closely:

- production variability agrees within 0.01–0.03 m³/h in all 15 cases;
- the maximum pressure agrees within 15 kPa, except IDV(13): 2818 vs 2787 kPa, mean of three seeds;
- the cost agrees within 1 $/h, except IDV(8) and IDV(13), which are random and drift disturbances whose realisation depends on the random-number stream.

**Trajectory-by-trajectory comparison.** Fig. 5 overlays the trajectories:

- for the deterministic disturbances IDV(1) and IDV(6), the reproduction is almost indistinguishable from Ricker's run, including the pressure dip and the stripper-level swing in IDV(1) and the production cut and pressure plateau in IDV(6);
- for IDV(8) and IDV(13) the responses have the same amplitude and character but a different phase, as expected from a different random sequence.

**Remaining gap.** %G variability is about 0.05 mol % higher in this work for most cases. This is attributed to the measurement-noise realisation of the Python simulator, because it also appears in normal operation.

![Fig. 5 – Comparison with Ricker's own archived closed-loop runs (green), this work (blue, seed 1) and the built-in controller (orange) for IDV(1), (6), (8) and (13).](../figures/fig5_comparison_with_ricker_archive.png)

## 6.5 Sensitivity to the parameter set: 1996 versus Simulink-2002

**Table 7 – Ricker structure with the 1996 (default) and Simulink-2002 parameters.**

| Case | Parameters | Production std (m³/h) | Stripper level min–max (%) | Separator level min–max (%) | Pmax (kPa) | Cost ($/h) |
|---|---|---|---|---|---|---|
| IDV(1) | 1996 (mean of 3 seeds) | 0.19 | 35.3–67.7 | 36.9–66.8 | 2756 | 172 |
| IDV(1) | Simulink-2002 | 0.21 | 21.3–89.7 | 41.8–61.6 | 2757 | 174 |
| IDV(6) | 1996 (mean of 3 seeds) | 0.73 | 39.3–57.3 | 37.0–57.9 | 2958 | 338 |
| IDV(6) | Simulink-2002 | 0.81 | 30.4–59.7 | 40.6–53.3 | 2959 | 337 |

**Effect of the Simulink-2002 parameters.** These use a faster production loop (Kc 3.2, Ti 120 min) and no purge-ratio clamp. With the full switching logic and anti-windup, the structure survives both disturbances with either parameter set. However, the faster production loop interacts with the stripper-level loop through the outlet ratios. Under IDV(1) it nearly doubles the stripper-level swing, to 21–90 % (Fig. 6), and under IDV(6) the stripper level falls to 30 %, the Downs & Vogel limit.

**Interpretation.** Ricker's gentler 1996 tuning of loop 8, identified from his archive, is the more robust choice at the base case. The 2002 file was tuned for his optimised operating point (P = 2800 kPa), not for the base case.

![Fig. 6 – Ricker structure with the 1996 parameters (default, blue) and the Simulink-2002 parameters (purple) for IDV(1) and IDV(6).](../figures/fig6_parameter_variant.png)

## 6.6 Summary against the Downs & Vogel objectives

| Objective (Downs & Vogel) | Result with Ricker's structure |
|---|---|
| 1. Keep the process variables at their setpoints | production, %G, pressure, levels and temperatures held at their setpoints in all non-saturating cases |
| 2. Respect operating constraints | no shutdown in 62 runs; pressure > 2895 kPa only in IDV(6), deliberately held at 2950 kPa; levels outside limits for 0.1 h in one IDV(13) run |
| 3. Minimise production and quality variability (±5 %) | 100 % of time within ±5 % in all cases except IDV(6), where production is cut by about 9 % |
| 4. Minimise movement of the gas-feed valves | feed-valve std 0.2 % and XMV 4 travel 0.2 %/h in normal operation, 7–16 times lower than the built-in controller |
| 5. Recover quickly and smoothly from setpoint changes | production and mix changes follow their rate limits; pressure change settles in 2.2 h |

# 7. Discussion

## 7.1 Why Ricker's structure works

1. **One throughput handle, propagated by ratios.** Because every feed and every outflow is a fixed ratio of Fp, a production change, or a production cut by the override, moves the whole plant consistently. The inventory loops only trim ratios. This is why production variability and feed-valve movement are low.
2. **Purge for pressure.** The purge is the only outlet for the inert B and for unreacted gas, so pairing it with reactor pressure also regulates the inert inventory without an analyser. The price is visible in IDV(1), (8) and (13): the purge ratio swings between its limits and the operating cost moves with it.
3. **Overrides sacrifice the least important objective first.** Under the loss of the A feed, production is given up (−9 %) to keep the reactor below 2950 kPa. The plant stays up, whereas the built-in controller trips.
4. **Feedforward carries %G.** The feedforward polynomials set the D/E split for a new %G target, and the feedback trim Eadj only removes the residual error. This is why the product-mix change does not disturb production.

## 7.2 What the reproduction shows about plantwide designs

**Implementation details matter as much as the pairing.** Two controllers with the same pairing behaved very differently:

- The first implementation, built from Ricker's later Simulink file alone, shut down under IDV(6) and let the stripper level swing between about 10 % and 90 % under IDV(1).
- The 1996 implementation, recovered from his archive, survives every disturbance and reproduces his archived trajectories.

Several apparently minor details made the difference: the A-feed-loss logic, outlet flows on (Fp − u8), the separator-level setpoint, the purge-ratio limit and the production-loop tuning. Even with all of these, the Simulink-2002 tuning of loop 8 still gives level swings of 21–90 % under IDV(1) (Fig. 6). Anti-windup between loop 8 and the override was also essential: without it the two loops fought until the plant shut down after 45 h of IDV(6). Reproducing a published plantwide structure therefore needs the full logic, not only the table of pairings and tunings.

## 7.3 Limitations

- **Single operating mode.** Only the base case (Mode 1) was studied. Ricker's optimised Mode 1 and Modes 2–6, including operation at maximum production with saturated feeds, were not repeated, and the feed-maximum logic was not implemented.
- **Own choices.** The Kc of the pressure override and the A-feed-loss detection rule are our own. Everything else comes from Ricker's files or was identified from his data.
- **Seeds.** Because of computing time:
  - three seeds were used for normal operation and IDV 1–17;
  - two for IDV 18;
  - one for IDV 19, 20, 12+15, the setpoint tests and the built-in reference runs.

  The seed-to-seed spread (bars in Fig. 4) is a few per cent, so smaller differences should not be over-interpreted.
- **Reduced reference set.** The built-in controller was run only for normal operation and the Downs & Vogel recommended and most severe disturbances. The Simulink-2002 variant was run only for IDV(1) and IDV(6).
- **Purge-B setpoint test.** This Downs & Vogel test cannot be applied to a structure without a %B loop.
- **Slow analyser loops.** The quality loops wait for analyser samples with 0.1–0.25 h sampling and dead time. They cannot correct fast composition variations; IDV(8) gives the largest %G deviation.
- **Limits of decentralised control.** No loop is economically optimising, and the constraint-handling priority is fixed by hand-designed overrides.

## 7.4 Improvements using advanced and intelligent control

- **Supervisory MPC / real-time optimisation on top of the decentralised layer.** The setpoints Ricker leaves free could be moved towards the cost optimum while the decentralised loops keep the plant stable: reactor pressure, reactor level, reactor temperature, yA, yAC, and the recycle, steam and agitator positions. Ricker (1995) shows that the optimum lies near 2800 kPa with the recycle and steam valves closed. Layering keeps the robustness of Ricker's loops and adds economics.
- **Constraint handling by optimisation instead of overrides.** A constrained MPC, or a priority-ordered (lexicographic) optimisation, can replace the hand-tuned overrides 18 and 19 and the feed-loss logic. The order in which objectives are sacrificed is then designed explicitly.
- **Soft sensors for the analyser loops.** A PLS or neural-network estimator of %G, yA and yAC from the fast measurements would remove most of the 0.1–0.25 h analyser delay from loops 13–15 and give a fall-back on analyser failure.
- **Gain scheduling or adaptive tuning.** The process gains change with production rate and product mix. Scheduling Kc on Fp, or adaptive tuning of the level and pressure loops, would keep performance across Modes 1–6.
- **Reinforcement learning as a supervisory tuner.** An agent trained on the simulator could adjust override thresholds and the pressure setpoint against the D&V cost, with the hard overrides kept as a safety layer.
- **Link to Activity 1.** The CVA fault detector of Activity 1 can run on the same measurements. It detected IDV(6) 3 min after onset, about 10 h before the pressure override engages here. Combining the two would let operators or a supervisory layer act early, for example by starting the production cut before the pressure limit is reached.

# 8. Conclusion

**What was achieved.** Ricker's (1996) decentralized structure was implemented on the course TEP simulator and evaluated against the Downs & Vogel objectives. Its design has:

- one production index that sets all feeds and outflows by ratio;
- inventory loops that trim the ratios;
- feedforward-plus-trim quality control;
- overrides for pressure, condenser saturation and A-feed loss.

**Parameters.** All parameters came from Ricker's own Simulink files or were identified from his archived 1996 runs. Only two choices are our own, and every difference is documented in Section 4.3.

**Results.**

- The controller ran through normal operation, all 20 Downs & Vogel disturbances, the IDV(12)+IDV(15) combination and three setpoint changes without a single shutdown.
- It kept production and product quality within the ±5 % targets in every case except the loss of the A feed. There it cut production by about 9 % by design, to hold the reactor pressure at 2950 kPa.
- It reproduced Ricker's archived results quantitatively.
- Compared with the simulator's built-in multi-loop controller, it reduced production variability five-fold and feed-valve movement by an order of magnitude at the same operating cost. It also survived IDV(6), which shuts the built-in controller down.

**Lessons.** The study shows that, in plantwide control:

- how a strategy is implemented matters as much as which loops are paired: ratio propagation, override priorities, anti-windup and switching logic decide whether the plant survives a severe disturbance;
- the structure has no economic optimisation and relies on slow analyser loops; supervisory MPC/RTO, soft sensors and adaptive or learning-based tuning, combined with the fault detection of Activity 1, are the natural next steps.

# 9. Reproduction (GitHub repository)

The Task 2 folder of the repository contains:

- **`src/`:**
  - `ricker_control.py`, the controller;
  - `simulate.py`, the simulation programme;
  - `analyze.py`, metrics, tables and figures;
  - `identify_ricker_tunings.py`, the identification from Ricker's archive;
  - `draw_structure.py`, Fig. 1;
  - `parse_simulink_mdl.py`;
  - `make_report_docx.py`.
- **`data/`:** the simulation runs (`.csv.gz`, 3-min sampling, all XMEAS, XMV, operating cost and internal controller signals) and `metadata.json`.
- **`reference/`:** Ricker's archived runs and the parsed Simulink block listings.
- **`results/` and `figures/`.**

To reproduce:

1. `pip install -r requirements.txt` and `pip install git+https://github.com/jkitchin/tennessee-eastman-profbraatz`
2. `python src/simulate.py`
3. `python src/identify_ricker_tunings.py`
4. `python src/draw_structure.py`
5. `python src/analyze.py`

# References

1. Downs, J.J., Vogel, E.F. (1993). A plant-wide industrial process control problem. *Computers & Chemical Engineering*, 17(3), 245–255.
2. Ricker, N.L. (1996). Decentralized control of the Tennessee Eastman Challenge Process. *Journal of Process Control*, 6(4), 205–221.
3. Ricker, N.L. (1995). Optimal steady-state operation of the Tennessee Eastman challenge process. *Computers & Chemical Engineering*, 19(9), 949–959.
4. Ricker, N.L., Lee, J.H. (1995). Nonlinear model predictive control of the Tennessee Eastman challenge process. *Computers & Chemical Engineering*, 19(9), 961–981.
5. McAvoy, T.J., Ye, N. (1994). Base control for the Tennessee Eastman problem. *Computers & Chemical Engineering*, 18(5), 383–413.
6. Lyman, P.R., Georgakis, C. (1995). Plant-wide control of the Tennessee Eastman problem. *Computers & Chemical Engineering*, 19(3), 321–331.
7. Price, R.M., Lyman, P.R., Georgakis, C. (1994). Throughput manipulation in plantwide control structures. *Industrial & Engineering Chemistry Research*, 33(5), 1197–1207.
8. Larsson, T., Hestetun, K., Hovland, E., Skogestad, S. (2001). Self-optimizing control of a large-scale plant: the Tennessee Eastman process. *Industrial & Engineering Chemistry Research*, 40(22), 4889–4901.
9. Chiang, L.H., Russell, E.L., Braatz, R.D. (2001). *Fault Detection and Diagnosis in Industrial Systems*. Springer, London.
10. Ricker, N.L. Tennessee Eastman challenge archive (Simulink models and closed-loop data). https://depts.washington.edu/control/LARRY/TE/download.html
11. Kitchin, J. *tennessee-eastman-profbraatz* (Python TEP simulator), v2.5. https://github.com/jkitchin/tennessee-eastman-profbraatz