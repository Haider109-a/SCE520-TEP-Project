# SCE 520 – Activity 1: Fault Detection for the Tennessee Eastman Process

This repository contains an unsupervised, generalised fault detector for the Tennessee Eastman Process (TEP), based on **canonical variate analysis (CVA)**. It is compared with PCA, dynamic PCA, an EWMA-filtered CVA and a dynamic autoencoder.

All detectors are trained on normal data only. They are tested on independent runs of all 20 simulator faults, and are never told which fault is active.

Simulator: [jkitchin/tennessee-eastman-profbraatz](https://github.com/jkitchin/tennessee-eastman-profbraatz), the course Colab simulator, run in closed loop.

## Headline results (independent test data, 3 replicates per fault)

| Detector | Mean DR, 17 detectable faults | FAR, unseen normal runs | Faults detected in 3/3 runs | Persistent false alarms |
|---|---|---|---|---|
| PCA | 73.3 % | 1.94 % | 15 | 0 |
| DPCA | 79.4 % | 1.36 % | 17 | 0 |
| **CVA (proposed)** | **94.4 %** | **1.12 %** | **17** | **0** |
| CVA-EWMA | 96.8 % | 1.53 % | 17 | 8 |
| Dynamic autoencoder | 81.4 % | 1.60 % | 17 | 0 |

IDV(3), IDV(9) and IDV(15) are not detected by any method, consistent with the literature. The per-fault tables are in `results/results_tables.md`, and the full write-up is in `report/Task1_Report.docx`.

## Repository layout

| Path | Content |
|---|---|
| `src/generate_data.py` | Simulates all data sets. Resumable; uses a separate seed for every run. |
| `src/detectors.py` | PCA, DPCA, CVA, EWMA wrapper, dynamic autoencoder, order selection, alarm limits, metrics |
| `src/evaluate.py` | Data analysis, training, limit calibration, evaluation, tables and figures |
| `src/benchmark_braatz.py` | Implementation check on the original Braatz data (protocol of Russell et al., 2000) |
| `src/make_report_docx.py` | Builds `report/Task1_Report.docx` from `report/Task1_Report.md` |
| `data/` | 70 generated CSV files and `metadata.json` (seeds, run lengths, shutdowns) |
| `data/braatz_benchmark/` | Original benchmark files d00–d21 (copied from the simulator repository) |
| `results/` | All result tables (CSV, JSON, Markdown) |
| `figures/` | Figures used in the report |
| `report/` | The report (Markdown and Word) |

## Data sets (`data/`)

All runs are closed loop, sampled every 3 min, each with a distinct random seed.

| File | Length | Use |
|---|---|---|
| `normal_train_r1..r3.csv` | 48 h | fit the models |
| `normal_cal_r1..r4.csv` | 24 h | set the alarm limits |
| `normal_test_r1..r3.csv` | 48 h | false-alarm test (unseen) |
| `idv01_r1.csv` … `idv20_r3.csv` | 28 h, fault on at t = 4 h | detection test (3 replicates per fault) |

Columns: `time_h`, `fault` (ground truth, used only for scoring), `XMEAS1`–`XMEAS41`, `XMV1`–`XMV12`. Runs that ended in a plant shutdown (all three IDV(6) runs and two IDV(18) runs) are shorter; `metadata.json` lists them.

## How to reproduce

Tested on Windows 10 with Python 3.12. No compiler is needed, because the simulator's pure-Python backend is used.

```bash
python -m venv .venv
.venv\Scripts\activate                 # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pip install git+https://github.com/jkitchin/tennessee-eastman-profbraatz
#   If pip cannot build the simulator, download the repository zip and add its
#   src/ folder to PYTHONPATH (or put its absolute path in a .pth file in
#   site-packages).

python src/generate_data.py            # ~80 min on 4 cores (--quick for a smoke test)
python src/evaluate.py                 # ~2 min: models, limits, metrics, figures
python src/benchmark_braatz.py         # ~1 min: check against Russell et al. (2000)
python src/make_report_docx.py         # rebuild the Word report
```

The generated data are already included, so `evaluate.py` can be run directly. In Google Colab, upload the folder, run `!pip install git+https://github.com/jkitchin/tennessee-eastman-profbraatz` and then the same commands. Colab may use the Fortran backend, which gives statistically equivalent but not bit-identical data.

## Method in brief

1. Autoscale with the normal training data. The constant `XMV12` is dropped, leaving 52 variables.
2. Lag order l = 5 from the small-sample AIC of a vector-ARX model. PCA and DPCA components are chosen by parallel analysis; the CVA state order (k = 41) by Larimore's AIC.
3. CVA statistics: Ts² (state space), Tr² (residual canonical space) and Q. A small ridge term on Σ_pp stabilises Tr².
4. Limits are set on independent normal calibration runs, at a common quantile chosen so that the combined alarm rate is 1 %. The decision rule is: alarm if any statistic exceeds its limit.
5. Metrics:
   - detection rate (fraction of post-onset samples in alarm);
   - false-alarm rate (normal test runs plus the pre-onset parts of the fault runs);
   - detection delay (first of 6 consecutive alarms, as in Russell et al., 2000).
