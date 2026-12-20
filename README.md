# SCE 520 Intelligent Process Control (KFUPM, Term 261) – TEP Project

**Student:** Haider Ali Ahmed (g202616460)

This repository contains the graded Activities 1 and 2 on the Tennessee Eastman Process (TEP). Both use the course simulator [jkitchin/tennessee-eastman-profbraatz](https://github.com/jkitchin/tennessee-eastman-profbraatz).

**Combined report (Activities 1 and 2):** [`SCE520_TEP_Combined_Report.pdf`](SCE520_TEP_Combined_Report.pdf)

| Folder | Activity | What it contains |
|---|---|---|
| [`activity1/`](activity1/) | 1. Fault detection for the TEP | CVA detector compared with PCA, DPCA, CVA-EWMA and a dynamic autoencoder. Also data for normal operation and all 20 faults, results, figures and the report. |
| [`activity2/`](activity2/) | 2. Plantwide decentralized control (Ricker, 1996) | Ricker's 19-loop structure on the simulator. Also 71 simulation runs, a comparison with Ricker's archived runs, results, figures and the report. |

Each folder has its own `README.md` with the layout, the data description and step-by-step instructions for reproducing every result (Python 3.12).

Quick start:

```bash
cd activity1            # or activity2
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pip install git+https://github.com/jkitchin/tennessee-eastman-profbraatz
```

Then follow the "How to reproduce" section of that folder's README.
