# SCE 520 – Activity 2: Plantwide Decentralized Control of the Tennessee Eastman Process

This folder reproduces and evaluates the decentralized plantwide control structure of
**Ricker (1996)** on the course TEP simulator
([jkitchin/tennessee-eastman-profbraatz](https://github.com/jkitchin/tennessee-eastman-profbraatz)).
Together with Activity 1 (`../Task 1`), it forms the combined TEP project. The combined report is
`report/SCE520_TEP_Combined_Report.docx` / `.pdf`.

## Contents

| Path | What it is |
|---|---|
| `report/Task2_Report.docx`, `.pdf`, `.md` | Activity 2 report: methodology, results, discussion |
| `report/SCE520_TEP_Combined_Report.docx`, `.pdf` | One report covering Activities 1 and 2, as the assignment requires |
| `src/ricker_control.py` | Ricker's 19-loop controller: ratio station, inventory, quality and temperature loops, overrides, A-feed-loss logic |
| `src/simulate.py` | Runs the 71-run simulation programme in parallel, is resumable, and computes the Downs & Vogel operating cost |
| `src/analyze.py` | Metrics, tables (`results/`) and figures 2–6 (`figures/`) |
| `src/identify_ricker_tunings.py` | Identifies the PI tunings and structural details behind Ricker's archived 1996 runs |
| `src/draw_structure.py` | Fig. 1, the control-structure diagram |
| `src/parse_simulink_mdl.py` | Dumps the blocks and parameters of Ricker's Simulink `.mdl` files |
| `src/make_report_docx.py` | Markdown → Word converter for the Task 2 report and the combined report |
| `data/` | 71 simulation runs (`<controller>__<scenario>__r<seed>.csv.gz`) plus `metadata.json` |
| `reference/ricker_archive/` | Ricker's archived closed-loop runs, IDV 1–15 (y, u, r, t files and `format.txt`) |
| `reference/ricker_simulink_*_blocks.txt` | Parsed block listing of Ricker's `MultiLoop_mode1.mdl` and `MultiLoop_mode3.mdl` |
| `results/` | `metrics_all_runs.csv`, `metrics_summary.csv`, the tables used in the report, and `results_tables.md` |
| `figures/` | Figures 1–6 of the report |

### Data files

Each `data/*.csv.gz` file holds one 50 h run sampled every 0.05 h (3 min). pandas reads the files
directly with `pd.read_csv(path)`. Columns:

- `time_h` and `cost_usd_h` (Downs & Vogel Table 9 operating cost);
- `XMEAS1`–`XMEAS41` and `XMV1`–`XMV12`;
- for Ricker-structure runs, the internal controller signals: `Fp`, `u8`, `u18`, `Eadj`, `prod_sp`,
  `pctG_sp`, `sepT_sp`, `P_sp`, `r1`–`r7` and `a_feed_lost`.

The disturbance or setpoint change starts at t = 1 h. `metadata.json` gives, for every run:

- controller, scenario, IDV list and setpoint change;
- random seed;
- shutdown time, if the plant shut down.

Run naming:

- `ricker__IDV06__r2` = Ricker structure, IDV(6), seed 2.
- `builtin__…` = the simulator's built-in controller.
- `ricker-simulink2002__…` = Ricker's structure with the parameters of his later Simulink file.

## Reproducing the results

```bash
# 1. environment (Python 3.12 was used)
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install git+https://github.com/jkitchin/tennessee-eastman-profbraatz

# 2. simulations (about 1.5 h on 9 cores; resumable, existing runs are skipped)
python src/simulate.py --workers 7
#    a subset only: python src/simulate.py --only IDV06

# 3. identification of Ricker's archived tunings, figures, tables
python src/identify_ricker_tunings.py
python src/draw_structure.py
python src/analyze.py

# 4. reports
python src/make_report_docx.py               # report/Task2_Report.docx
python src/make_report_docx.py --combined    # report/SCE520_TEP_Combined_Report.docx
```

The simulations are deterministic for a given seed (see `SEEDS` in `src/simulate.py`).

## Sources

- J.J. Downs, E.F. Vogel (1993). A plant-wide industrial process control problem. *Comput. Chem. Eng.* 17, 245–255.
- N.L. Ricker (1996). Decentralized control of the Tennessee Eastman Challenge Process. *J. Process Control* 6, 205–221.
- Ricker's TE code and data: https://depts.washington.edu/control/LARRY/TE/download.html
  - `temex.zip`: Simulink models `MultiLoop_mode1.mdl` and `MultiLoop_mode3.mdl`.
  - `IDVs/idv1.zip` … `idv15.zip`: archived closed-loop runs. These are redistributed here unchanged in
    `reference/ricker_archive`, for comparison only.
