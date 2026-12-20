TITLE: Tennessee Eastman Process: Fault Detection and Plantwide Decentralized Control
SUBTITLE: SCE 520 Intelligent Process Control (Term 261) – Combined TEP project report (Activities 1 and 2)
SUBTITLE: Student: [NAME] – ID: [STUDENT ID] – GitHub: [REPOSITORY LINK]

# Overview

This report covers the two Tennessee Eastman (TE) process activities of the SCE 520 graded project. Both use the course simulator (jkitchin/tennessee-eastman-profbraatz, Python backend). All programs, datasets, results and reproduction instructions are in the GitHub repository: `activity1/` holds the contents of the Task 1 folder and `activity2/` the contents of the Task 2 folder.

**Part A – Activity 1: Fault detection.**

- *Data.* Normal operating data and data for all 20 faults (IDV 1–20) were generated, with independent training, calibration and test runs.
- *Methods.* A canonical variate analysis (CVA) detector was developed and compared with PCA, dynamic PCA, an EWMA-filtered CVA and a dynamic autoencoder.
- *Validation.* All detectors were tested on independent data without being given the fault identity.
- *Result.* CVA detected all 17 detectable faults in every test run: mean detection rate 94.4 %, false-alarm rate 1.12 %. IDV 3, 9 and 15 were not detected by any method, which is reported openly.

**Part B – Activity 2: Plantwide decentralized control.**

- *Implementation.* Ricker's (1996) 19-loop decentralized structure was implemented on the simulator. Its parameters were taken from Ricker's own Simulink files or identified by regression from his archived 1996 closed-loop runs, and every difference from the original is documented.
- *Tests.* 71 runs of 50 h: normal operation, three Downs & Vogel setpoint changes, all 20 disturbances and IDV(12)+IDV(15).
- *Result.* No shutdown in any test, and production and G within ±5 % in every case except the A-feed loss, where production is deliberately cut by about 9 % to respect the pressure limit. The results match Ricker's archived runs closely (e.g. production std 0.73 vs 0.73 m³/h under IDV 6). Compared with the simulator's built-in controller, the structure gives five times lower production variability and survives IDV(6), which shuts the built-in controller down.

Figures and tables are numbered per part (Fig. A.1 … in Part A, Fig. B.1 … in Part B).
