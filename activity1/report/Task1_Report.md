TITLE: Activity 1 – Fault Detection for the Tennessee Eastman Process
SUBTITLE: SCE 520 Intelligent Process Control (Term 261) – Combined TEP project report, Part 1
SUBTITLE: Student: [NAME] – ID: [STUDENT ID] – GitHub: [REPOSITORY LINK]

# 1. Objective and summary

The aim was to build one general fault detector for the Tennessee Eastman Process (TEP). The detector must:

- flag any of the simulator's faults,
- be trained on normal operation only,
- never be told which fault is present,
- be scored on independent test data by detection rate (DR), false-alarm rate (FAR) and detection delay.

The proposed detector is based on **canonical variate analysis (CVA)**. It combines three statistics (Ts², Tr² and Q). Its alarm limits come from independent normal runs. Four reference detectors were tested on exactly the same data:

- static PCA,
- dynamic PCA (DPCA),
- an EWMA-filtered version of the CVA detector,
- a dynamic autoencoder (DAE, machine learning).

**Main results.** These come from 60 independent faulty runs (20 faults × 3 replicates) and about 7,400 independent normal samples.

- **Detection rate.** The CVA detector detects **17 of the 20 faults in every replicate**. Its mean DR is **94.4 %** over the 17 detectable faults, against 73.3 % for PCA and 79.4 % for DPCA.
- **False alarms.** The FAR on unseen normal test runs is **1.1 %** (target 1 %), with **no persistent false alarms**.
- **Missed faults.** IDV(3), IDV(9) and IDV(15) are **not detected** by any method. This agrees with the TEP literature.
- **Biggest gains over PCA/DPCA.** These are on the hard random and unknown faults:
  - IDV(16): 92 % vs 14 %
  - IDV(19): 99 % vs 54 %
  - IDV(10): 87 % vs 35 %
  - IDV(5): 88 % vs 42 %
- **Implementation check.** The same code was run on the original Braatz benchmark data using the protocol of Russell et al. (2000). It reproduces the paper's main finding: the residual CVA statistic Tr² is the most sensitive statistic.

# 2. Literature review

**The benchmark.** Downs and Vogel (1993) published the TEP as a plant-wide control and monitoring challenge. It has:

- five units: reactor, condenser, vapour–liquid separator, recycle compressor and product stripper;
- 41 measured variables, XMEAS(1–41), of which XMEAS(23–41) are sampled analysers;
- 12 manipulated variables, XMV(1–12);
- 20 programmed process disturbances (faults), IDV(1–20): steps, random variations, a slow drift, sticking valves and five faults of unknown type.

The process is open-loop unstable, so all monitoring data are produced under closed-loop control. The course simulator uses the decentralised multi-loop control of Ricker (1996).

**Multivariate statistical process monitoring (MSPM).** Principal component analysis (PCA) splits the correlated measurements into two subspaces:

- a principal subspace, monitored by Hotelling's T²;
- a residual subspace, monitored by the squared prediction error Q (SPE). Its control limit was derived by Jackson and Mudholkar (1979).

PCA assumes the samples are independent in time. TEP data, however, are strongly autocorrelated. **Dynamic PCA** (Ku, Storer and Georgakis, 1995) therefore adds time-lagged copies of the variables to each sample. Ku et al. choose the number of components by **parallel analysis** (Horn, 1965).

**Canonical variate analysis.** CVA is a subspace identification method (Larimore, 1990). It finds the linear combinations of past data that best predict future data. In other words, it builds a minimal state-space model of the normal dynamics.

**Russell, Chiang and Braatz (2000)** compared PCA, DPCA and CVA on the TEP and proposed the residual statistic Tr². Their main findings were:

1. Residual-space statistics (Q, Tr²) are usually more sensitive than score/state-space statistics.
2. CVA Tr² gave the lowest missed-detection rate and the shortest delays for most faults.
3. Theoretical limits gave much more than 1 % false alarms for DPCA-Q and all CVA statistics (testing-set FAR of 28 % for DPCA-Q and 8–13 % for CVA). They therefore re-calibrated thresholds on normal data.
4. IDV(3), IDV(9) and IDV(15) could not be detected by any method.

Their detection delay is the first time the threshold is exceeded, counting only runs of **six consecutive** exceedances. This report uses the same definition. Chiang, Russell and Braatz (2001) and Yin et al. (2012) compared many more data-driven methods and confirmed this set of hard faults.

**Machine-learning detectors.** Kernel PCA, ICA, support vector data description and deep neural networks (autoencoders, LSTMs) have also been applied to the TEP. Many recent works train on the large Rieth et al. (2017) data set. Supervised classifiers need labelled examples of every fault, which conflicts with this activity's requirement that the detector is not told the fault identity. This work therefore uses **unsupervised** detectors, trained on normal data only. The ML representative is an autoencoder whose reconstruction error serves as the alarm statistic.

**EWMA charts.** Exponentially weighted moving-average charts (Roberts, 1959; Lowry et al., 1992) increase sensitivity to small, persistent shifts. The price is a slower response and correlated alarms.

# 3. Simulator, data generation and data analysis

## 3.1 Simulator

The data come from the course simulator, *jkitchin/tennessee-eastman-profbraatz* (v2.5), the package used in the Google Colab class activity. Settings:

- **Control:** closed loop with Ricker-type decentralised PI control.
- **Integration:** 1-second steps.
- **Recording:** every 3 min (180 steps), as in the Braatz benchmark.
- **Backend:** the pure-Python backend. The Windows PC used has no Fortran compiler; the package documents the two backends as statistically equivalent.

## 3.2 Data sets

Each run uses its own random seed (listed in `data/metadata.json`). The training, calibration and test sets are therefore statistically independent.

| Data set | Runs | Length | Samples | Used for |
|---|---|---|---|---|
| Normal – training | 3 | 48 h | 2,880 | fitting the models only |
| Normal – calibration | 4 | 24 h | 1,920 | setting alarm limits only |
| Normal – test | 3 | 48 h | 2,880 | false-alarm rate (unseen) |
| Faulty – test | 20 faults × 3 replicates | 28 h, fault on at 4 h | 560 per run | detection rate, delay, plus pre-onset FAR |

In total there are 70 simulations covering 2,064 simulated hours. Each CSV file holds `time_h`, `fault`, XMEAS1–41 and XMV1–12. The `fault` column is the ground truth (0 before onset, IDV number after). It is used **only for scoring** and is never passed to a detector.

## 3.3 Data analysis

- **Monitored variables.** XMV(12), the agitator speed, is constant under closed-loop control and was removed. This leaves **52 monitored variables**, the same set as in Russell et al. (2000).
- **Shutdowns.** The plant tripped (safety shutdown) in five fault runs:
  - IDV(6), A feed loss: all 3 replicates, about **6.0 h after onset**;
  - IDV(18): 2 of 3 replicates, **10–11 h after onset**.

  These runs are scored on the data recorded before the trip.
- **Fault visibility.** Fig. 1 shows raw trajectories, and Fig. 2 the standardised mean shift of every variable after each fault. Three groups of faults emerge:
  - **Large mean shifts** (more than 7 normal standard deviations): IDV(1, 2, 4, 6, 7, 17, 18). For example, IDV(4) moves the reactor cooling-water valve XMV(10) by 7 SD. The controllers absorb the disturbance, so the change shows up in an MV rather than in reactor temperature.
  - **Little mean shift but a large change in variance or dynamics:** IDV(11) and IDV(14), with about 7–14 times the normal SD of XMV(10) and XMEAS(9). IDV(12) and IDV(13) behave similarly, with mean shifts of only 2–4 SD but variance ratios of 8.5–12.
  - **Almost invisible** (largest mean shift 0.25–0.55 SD, variance ratio about 1.1): IDV(3, 9, 15), and also IDV(10, 16, 19) in mean terms. These are the faults that a static, mean-based method misses.
- **IDV(5)** produces a large transient. Within about 10 h the condenser cooling-water loop compensates, and afterwards only the dynamics of a few loops remain different (Fig. 1, Fig. 6).
- **Autocorrelation.** The data are strongly autocorrelated. The vector-ARX order chosen by AICc is **l = 5**, i.e. 15 min of history. This motivates the dynamic methods.

![Fig. 1 – Raw trajectories of four variables for a normal run and four faults (fault on at 4 h).](../figures/fig1_trajectories.png)

![Fig. 2 – Standardised mean shift of each variable after each fault (log scale). IDV(3), (9) and (15) leave every variable within about 0.3 SD of normal.](../figures/fig2_mean_shift_heatmap.png)

# 4. Fault-detection methodology

## 4.1 Pre-processing and model orders

All variables are autoscaled with the mean and standard deviation of the normal training data. Every model order is chosen from the **training data only**, with a published, objective rule:

| Quantity | Rule | Result |
|---|---|---|
| Lag order l (DPCA, CVA, DAE) | small-sample AIC of a vector-ARX model (Russell et al., 2000) | l = 5 |
| PCA components | Horn's parallel analysis | 11 (55 % of variance) |
| DPCA components (260 lagged inputs) | Horn's parallel analysis | 43 (67 % of variance) |
| CVA state order k | Larimore's AIC of the CVA state-space model | k = 41 (219 residual directions) |
| DAE bottleneck | equal to the DPCA order | 43 |

![Fig. 3 – Model-order selection from the training data.](../figures/fig3_model_order.png)

## 4.2 Detectors

**PCA and DPCA.** Let x be the scaled vector: 52 variables for PCA, or the 260 lagged values [x(t), x(t−1), …, x(t−4)] for DPCA. With retained loadings P and eigenvalues Λ:

$$ T² = xᵀ P Λ⁻¹ Pᵀ x ,     Q = ‖ (I − P Pᵀ) x ‖²

**CVA (proposed detector).** The past vector p(t) = [x(t), …, x(t−l+1)] uses only data available at time t. The future vector f(t) = [x(t+1), …, x(t+l)] is needed during training only. With the covariance matrices Σpp, Σff and Σpf, CVA takes the singular value decomposition

$$ Σpp^(−½) · Σpf · Σff^(−½) = U S Vᵀ ,     J = Uᵀ · Σpp^(−½)

Its first k rows Jk give the canonical states, and the remaining q = 260 − k rows Jq give the residual canonical variables. Three statistics are monitored (Russell et al., 2000):

$$ Ts² = ‖ Jk p(t) ‖² ,     Tr² = ‖ Jq p(t) ‖² ,     Q = ‖ (I − Jkᵀ Jk) p(t) ‖²

- Ts² measures changes inside the normal dynamic state space.
- Tr² and Q detect new states, i.e. dynamics that never occur in normal operation.

Russell et al. noted that Tr² is over-sensitive because Σpp must be inverted. The held (zero-order-hold) analyser signals make Σpp almost singular. A small ridge term (10⁻³ of the mean eigenvalue) was therefore added to Σpp before the inverse square root.

**CVA-EWMA (improvement variant).** Each CVA statistic s is filtered as s̃(t) = 0.2 s(t) + 0.8 s̃(t−1). The aim is to raise sensitivity to small, persistent faults.

**Dynamic autoencoder (DAE, machine learning).** This is a 260-96-43-96-260 tanh multilayer perceptron (scikit-learn) trained on the same lagged normal data. Training used early stopping and stopped after 186 epochs. The monitoring statistic is the squared reconstruction error.

## 4.3 Alarm limits and decision rule

The F, χ² and Jackson–Mudholkar limits assume independent Gaussian samples. On TEP data they give far too many false alarms. On our normal test data the 99 % theoretical limits gave the following FAR:

| Detector | FAR with theoretical 99 % limits |
|---|---|
| PCA | 3.6 % |
| DPCA | 6.7 % |
| CVA | 13.0 % |
| DAE | 5.4 % |

Following the threshold re-calibration of Russell et al., all limits were set **empirically on the four independent normal calibration runs**. For each detector, all of its statistics use the same quantile level of their calibration distribution. That level is found by bisection so that the **combined** alarm rate (any statistic above its limit) is 1 % on the calibration data. The resulting levels are 99.5 % for PCA and DPCA, 99.7 % for CVA, 99.6 % for CVA-EWMA and 99.0 % for the DAE.

**Decision rule.** At every sample, the detector raises an alarm if any of its statistics exceeds its limit. It uses only the 52 measurements and never the fault number.

## 4.4 Performance measures

Every measure is computed per run and then averaged over the 3 replicates.

- **DR** (detection rate) is the fraction of samples after onset that are in alarm.
- **FAR** (false-alarm rate) is the fraction of normal samples in alarm. It is computed on:
  - the 3 unseen normal test runs, and
  - the 4 h before onset in all 60 fault runs.
- **Detection delay** is the time from fault onset to the first of **6 consecutive** alarms (Russell et al., 2000). "n.d." means no such run of alarms occurred after onset.
- **Persistent false-alarm episodes** are runs of 6 or more consecutive alarms on normal data. This is the operator-relevant false-alarm measure.

## 4.5 Validation of the implementation on the Braatz benchmark

Before using the generated data, the same code was run on the original Braatz benchmark files that ship with the simulator:

- `d00.dat` for training (500 samples);
- `dXX_te.dat` for testing (960 samples, fault after sample 160).

The protocol of Russell et al. (2000) was followed. The results are in `results/benchmark_*.csv`.

| Statistic | FAR, theoretical limit (this work) | FAR, Russell et al. Table 3 | Mean MDR (17 faults*), this work |
|---|---|---|---|
| PCA T² | 1.5 % | 1.4 % | 37.7 % |
| PCA Q | 7.9 % | 1.6 % | 24.9 % |
| DPCA T² | 2.1 % | 0.6 % | 37.3 % |
| DPCA Q | 19.6 % | 28.1 % | 23.8 % |
| CVA Ts² | 9.6 % | 8.3 % | 30.5 % |
| CVA Tr² | 7.0 % | 12.6 % | **7.2 %** |
| CVA Q | 9.1 % | 8.7 % | 24.7 % |

\* MDR = missed detection rate, with thresholds at the 10th-highest value of the normal test set, as in Russell et al. The mean is over IDV(1–20) excluding 3, 9 and 15.

The results agree with the paper's conclusions:

- Tr² is the most sensitive statistic: its mean MDR is 7.2 % against 24–38 % for the others, and it gives the lowest MDR on the most faults.
- DPCA-Q and the CVA statistics give FARs well above 1 % with theoretical limits.
- IDV(3), (9) and (15) remain undetected, with MDR ≥ 94 %.
- IDV(5) is detected persistently only by CVA Tr²: MDR 0.2 % against 75 % for PCA/DPCA.

Small differences from the paper are expected. Russell et al. used the Lyman–Georgakis control structure and their own lag and order choices (l = 3, k = 29); here AICc gave l = 2 and k = 25 for the 500-sample benchmark training set.

# 5. Results on independent test data

## 5.1 False alarms

| Detector | FAR normal test runs | FAR 4 h before onset (60 runs) | FAR all normal data | Persistent false-alarm episodes |
|---|---|---|---|---|
| PCA | 1.94 % | 3.27 % | 2.77 % | 0 |
| DPCA | 1.36 % | 2.08 % | 1.80 % | 0 |
| **CVA (proposed)** | **1.12 %** | **1.38 %** | **1.28 %** | **0** |
| CVA-EWMA | 1.53 % | 2.46 % | 2.10 % | **8** |
| DAE | 1.60 % | 1.07 % | 1.28 % | 0 |

The CVA detector stays closest to the 1 % design target on unseen data and never produces a persistent false alarm. PCA and DPCA exceed the target more. Their limits were set at a single quantile of only 1,920 calibration samples, and the first hours of each run carry a small start-up transient. EWMA filtering keeps the false-alarm *rate* low but turns isolated exceedances into long alarm episodes: 8 episodes in 63 normal segments (Fig. 7).

![Fig. 7 – Normal test run 1, never used for training or calibration: largest statistic/limit ratio for each detector (an alarm is any value above 1).](../figures/fig7_normal_test_run.png)

## 5.2 Detection rate per fault

The table gives the detection rate (%) per fault, as the mean of 3 independent test runs.

| Fault | Description | PCA | DPCA | **CVA** | CVA-EWMA | DAE |
|---|---|---|---|---|---|---|
| IDV(1) | A/C feed ratio (step) | 99.4 | 99.4 | **99.7** | 99.5 | 99.4 |
| IDV(2) | B composition (step) | 98.1 | 97.8 | **97.8** | 97.8 | 97.5 |
| IDV(3) | D feed temperature (step) | 0.6 | 0.8 | **0.8** | 0.8 | 0.9 |
| IDV(4) | Reactor CW inlet temp. (step) | 97.5 | 100.0 | **100.0** | 99.9 | 100.0 |
| IDV(5) | Condenser CW inlet temp. (step) | 39.8 | 42.2 | **88.3** | 99.8 | 42.2 |
| IDV(6) | A feed loss (step) | 100.0 | 100.0 | **100.0** | 100.0 | 100.0 |
| IDV(7) | C header pressure loss (step) | 100.0 | 100.0 | **100.0** | 100.0 | 100.0 |
| IDV(8) | A, B, C feed composition (random) | 96.3 | 96.5 | **97.0** | 96.9 | 96.6 |
| IDV(9) | D feed temperature (random) | 0.8 | 0.6 | **0.8** | 1.0 | 1.3 |
| IDV(10) | C feed temperature (random) | 28.1 | 35.4 | **87.1** | 91.3 | 44.2 |
| IDV(11) | Reactor CW inlet temp. (random) | 68.4 | 91.7 | **92.9** | 98.3 | 92.8 |
| IDV(12) | Condenser CW inlet temp. (random) | 97.8 | 98.5 | **98.6** | 98.5 | 98.1 |
| IDV(13) | Reaction kinetics (drift) | 87.6 | 88.9 | **91.2** | 91.6 | 88.8 |
| IDV(14) | Reactor CW valve (sticking) | 99.7 | 99.8 | **99.9** | 99.7 | 99.9 |
| IDV(15) | Condenser CW valve (sticking) | 1.1 | 1.5 | **1.3** | 1.0 | 1.5 |
| IDV(16) | Unknown | 8.4 | 13.7 | **92.2** | 96.0 | 24.7 |
| IDV(17) | Unknown | 85.6 | 92.2 | **95.5** | 95.2 | 92.7 |
| IDV(18) | Unknown | 85.0 | 85.4 | **87.9** | 87.5 | 85.7 |
| IDV(19) | Unknown | 16.1 | 54.2 | **99.4** | 99.3 | 64.2 |
| IDV(20) | Unknown | 38.6 | 54.3 | **77.8** | 93.5 | 56.9 |
| | **Mean, 17 detectable faults** | **73.3** | **79.4** | **94.4** | **96.8** | **81.4** |
| | **Mean, all 20 faults** | **62.4** | **67.6** | **80.4** | **82.4** | **69.4** |

![Fig. 4 – Detection rate per fault and detector.](../figures/fig4_detection_rate.png)

## 5.3 Detection delay

The table gives the detection delay in minutes. Each value is the time to the first of 6 consecutive alarms, averaged over the replicates that detected the fault. "(x/3)" means the fault was detected in x of the 3 runs.

| Fault | PCA | DPCA | **CVA** | CVA-EWMA | DAE |
|---|---|---|---|---|---|
| IDV(1) | 12 | 12 | **7** | 10 | 11 |
| IDV(2) | 33 | 35 | **39** | 35 | 40 |
| IDV(3) | n.d. | n.d. | **n.d.** | 204 (1/3)† | n.d. |
| IDV(4) | 3 | 3 | **3** | 5 | 3 |
| IDV(5) | 4 | 4 | **4** | 6 | 4 |
| IDV(6) | 3 | 3 | **3** | 3 | 3 |
| IDV(7) | 3 | 3 | **3** | 3 | 3 |
| IDV(8) | 55 | 54 | **46** | 48 | 53 |
| IDV(9) | n.d. | n.d. | **n.d.** | 156 (1/3)† | n.d. |
| IDV(10) | 596 | 221 | **98** | 94 | 204 |
| IDV(11) | 28 | 30 | **30** | 25 | 29 |
| IDV(12) | 29 | 25 | **26** | 25 | 27 |
| IDV(13) | 144 | 138 | **124** | 124 | 136 |
| IDV(14) | 7 | 6 | **5** | 8 | 5 |
| IDV(15) | n.d. | n.d. | **n.d.** | n.d. | n.d. |
| IDV(16) | 303 (1/3) | 596 | **42** | 45 | 157 |
| IDV(17) | 81 | 78 | **68** | 72 | 76 |
| IDV(18) | 141 | 124 | **106** | 108 | 123 |
| IDV(19) | 15 (1/3) | 59 | **12** | 13 | 45 |
| IDV(20) | 160 | 147 | **108** | 100 | 145 |
| **Faults detected in 3 of 3 runs** | 15 | 17 | **17** | 17 | 17 |

† These are not true detections. The DR for these runs is at the false-alarm level, and the alarm runs are the same kind of persistent episodes that CVA-EWMA also produces on normal data.

![Fig. 5 – Detection delay per fault (log scale; × = not detected).](../figures/fig5_detection_delay.png)

## 5.4 Which CVA statistic detects what

The table gives the detection rate (%) of each CVA statistic.

| Fault | Ts² | Tr² | Q | Combined |
|---|---|---|---|---|
| IDV(4) | 2.8 | 100.0 | 20.6 | 100.0 |
| IDV(5) | 39.1 | 87.7 | 40.1 | 88.3 |
| IDV(7) | 55.9 | 100.0 | 99.9 | 100.0 |
| IDV(10) | 69.4 | 86.5 | 76.1 | 87.1 |
| IDV(11) | 12.6 | 92.6 | 42.8 | 92.9 |
| IDV(16) | 53.6 | 92.1 | 68.5 | 92.2 |
| IDV(19) | 1.3 | 99.4 | 5.7 | 99.4 |
| IDV(20) | 51.9 | 77.2 | 52.2 | 77.8 |

The full table is in `results/results_tables.md`. On the faults that are hard to detect, Tr² does almost all the work.

![Fig. 6 – CVA statistics divided by their alarm limits for every fault (replicate 1); values above 1 are alarms.](../figures/fig6_cva_charts_all_faults.png)

![Fig. 8 – All five detectors on IDV(4), (5), (11) and (19).](../figures/fig8_detector_comparison.png)

# 6. Discussion

## 6.1 What works and why

- **One detector covers every detectable fault.** The CVA detector is trained once on normal data and detects each of the 17 detectable faults in every one of their 51 test runs. It does this without knowing which fault is present, while keeping the FAR at about 1 % and producing no persistent false alarms.
- **Step faults** IDV(1, 4, 5, 6, 7, 14) are confirmed within **3–7 min**, i.e. at the first possible sample of a 6-sample alarm run. IDV(2) takes 39 min because the B-composition change is first seen in the analyser signals, which are sampled every 6–15 min.
- **Slow and random faults** IDV(8, 12, 13, 17, 18) are detected within 26–124 min, with DR of 88–99 %.
- **Advantage over PCA/DPCA.** The gain comes from the **residual canonical statistic Tr²**. Faults such as IDV(4), (11), (16) and (19) change the *dynamic relations* between the controllers and the process, not the mean levels. For example, IDV(19) moves no variable by more than 0.3 SD (Fig. 2), yet it creates canonical directions that never occur in normal data, which Tr² flags at 99 % DR (Fig. 8). DPCA spreads the same information over 260 correlated lagged inputs, and its Q statistic is dominated by the noise of the held analyser signals.
- **IDV(5).** With DPCA, the fault looks as if it disappears after about 10 h: DR is only 42 %, and the Q statistic returns below its limit (Fig. 8). CVA Tr² stays above its limit, giving a DR of 88 %. This is the behaviour Russell et al. report: the fault persists, and the controllers only hide it.
- **DPCA vs PCA.** Adding lags helps for the dynamic faults: IDV(11) improves from 68 % to 92 %, and IDV(19) from 16 % to 54 %. It does not change the result for step faults.
- **The DAE** performs about like DPCA (81.4 % mean DR). Unlike CVA it has no explicit "future-given-past" structure. With only 2,880 training samples, a 260-input network also cannot learn the normal dynamics much better than a linear model. Its validation R² was 0.64.
- **CVA-EWMA.** This variant has the highest mean DR (96.8 %), with clear gains on IDV(5), (11) and (20). It pays for that with 8 persistent false-alarm episodes on normal data and slightly longer delays for abrupt faults. It is therefore recommended only as a secondary "slow fault" channel, not as the primary alarm.

## 6.2 Missed detections (reported honestly)

- **IDV(3), IDV(9) and IDV(15) are not detected by any of the five methods.** Their DR of 0.6–1.5 % equals the false-alarm rate. These faults are a D-feed temperature step, D-feed temperature noise, and a sticking condenser cooling-water valve. The control system rejects them so completely that no measured variable moves by more than about 0.3 SD, and no variance ratio exceeds 1.14 (Section 3.3, Fig. 2). This agrees with Russell et al. (2000), Chiang et al. (2001) and Yin et al. (2012), who treat these faults as practically unobservable from the 52 measurements.
- The 1-in-3 "detections" of IDV(3) and IDV(9) by CVA-EWMA are **false alarms**, not real detections.
- **IDV(20)** has a CVA DR of 77.8 %, and **IDV(18)** 87.9 %. These are only partial detections. IDV(20) is intermittent, and between bursts the statistics drop back below the limit (Fig. 6). IDV(18) runs were cut short by plant shutdowns in 2 of 3 replicates.
- **IDV(10)**: CVA needs 98 min on average to raise a sustained alarm.

## 6.3 Limitations

1. **Small data sets.** The models were fitted on 2,880 normal samples and the limits set on 1,920. The empirical 99.7 % quantile is therefore uncertain, which is why the FAR on unseen data is 1.1–1.9 % rather than exactly 1 %.
2. **Linear, stationary model.** CVA, PCA and DPCA assume one fixed operating point. A deliberate set-point or production-rate change would raise alarms; such a change would need an adaptive (recursive) model or a separate model for each mode.
3. **Sample-wise DR undervalues faults that control compensates.** IDV(5) and IDV(20) are examples. For an operator, the run-level verdict (detected or not, and how fast) is more meaningful.
4. **Simulator scope.** The data come from one control structure (Ricker) and the Python backend. Faults IDV(6) and IDV(18) lead to plant shutdowns that do not occur in the original Braatz data, so absolute numbers are not directly comparable with the literature. Section 4.5 makes that comparison on the original data instead.
5. **Replicates.** Each fault was tested on only 3 replicates. The spread between replicates is small for most faults (see `results/per_fault_metrics.csv`, columns dr_min and dr_max). It is larger for IDV(10), (16) and (20).

## 6.4 Possible improvements

- **More normal data.** More and longer normal runs, with limits estimated by kernel density or extreme-value fitting rather than a single empirical quantile.
- **Adaptive models.** Recursive or moving-window CVA, to follow slow normal drifts and operating-point changes.
- **Better small-fault detection.** A multivariate EWMA or CUSUM applied to the residual canonical variables themselves rather than to the summary statistics. This should keep the sensitivity gain of CVA-EWMA while giving fewer long false-alarm episodes.
- **Non-linear and non-Gaussian methods.** Kernel CVA, ICA, or LSTM and variational autoencoders trained on much larger normal data sets, such as Rieth et al. (2017). All of these remain unsupervised.
- **Fault identification** (optional in this activity). Contribution or reconstruction-based contribution plots of Tr² would point the operator to the responsible variables. For example, XMV(10) and XMEAS(9) are the main contributors for IDV(4), (11) and (14).

# 7. Conclusion

A generalised, unsupervised fault detector for the Tennessee Eastman Process was built from canonical variate analysis. Model orders were chosen objectively from normal training data, using AICc for the lag order and Larimore's AIC for the state order. The alarm limits were calibrated on independent normal runs.

- On 60 independent faulty runs, the detector found **17 of the 20 faults in every replicate**, with a **mean DR of 94.4 %** and typical delays of **3–7 min for step faults**.
- On unseen normal data it kept a **1.1 % false-alarm rate with no persistent false alarms**.
- It clearly outperformed static PCA, dynamic PCA and a dynamic autoencoder.
- IDV(3), IDV(9) and IDV(15) were not detected. They leave no measurable trace in the 52 variables, in line with the literature.

The implementation was also checked against the original benchmark data and reproduces the findings of Russell et al. (2000). All programs, data sets, results and reproduction instructions are in the GitHub repository.

# 8. Reproduction (GitHub repository)

| Item | Location |
|---|---|
| Data generator | `src/generate_data.py` |
| Detectors (PCA, DPCA, CVA, EWMA, DAE, limits, metrics) | `src/detectors.py` |
| Training, calibration, evaluation, tables and figures | `src/evaluate.py` |
| Benchmark check against Russell et al. (2000) | `src/benchmark_braatz.py` |
| Generated data (70 CSV files) and seeds/shutdown log | `data/`, `data/metadata.json` |
| Original Braatz benchmark files | `data/braatz_benchmark/` |
| Result tables | `results/` |
| Figures | `figures/` |

To reproduce:

1. `pip install -r requirements.txt`
2. `pip install git+https://github.com/jkitchin/tennessee-eastman-profbraatz`
3. `python src/generate_data.py` (about 80 min on a 4-core laptop; it can be resumed if interrupted)
4. `python src/evaluate.py` (about 2 min)
5. `python src/benchmark_braatz.py`

# References

1. Downs, J.J., Vogel, E.F. (1993). A plant-wide industrial process control problem. *Computers & Chemical Engineering*, 17(3), 245–255.
2. Ricker, N.L. (1996). Decentralized control of the Tennessee Eastman Challenge Process. *Journal of Process Control*, 6(4), 205–221.
3. Russell, E.L., Chiang, L.H., Braatz, R.D. (2000). Fault detection in industrial processes using canonical variate analysis and dynamic principal component analysis. *Chemometrics and Intelligent Laboratory Systems*, 51, 81–93.
4. Ku, W., Storer, R.H., Georgakis, C. (1995). Disturbance detection and isolation by dynamic principal component analysis. *Chemometrics and Intelligent Laboratory Systems*, 30, 179–196.
5. Larimore, W.E. (1990). Canonical variate analysis in identification, filtering, and adaptive control. *Proc. 29th IEEE Conference on Decision and Control*, 596–604.
6. Jackson, J.E., Mudholkar, G.S. (1979). Control procedures for residuals associated with principal component analysis. *Technometrics*, 21(3), 341–349.
7. Horn, J.L. (1965). A rationale and test for the number of factors in factor analysis. *Psychometrika*, 30, 179–185.
8. Chiang, L.H., Russell, E.L., Braatz, R.D. (2001). *Fault Detection and Diagnosis in Industrial Systems*. Springer, London.
9. Yin, S., Ding, S.X., Haghani, A., Hao, H., Zhang, P. (2012). A comparison study of basic data-driven fault diagnosis and process monitoring methods on the benchmark Tennessee Eastman process. *Journal of Process Control*, 22, 1567–1581.
10. Lowry, C.A., Woodall, W.H., Champ, C.W., Rigdon, S.E. (1992). A multivariate exponentially weighted moving average control chart. *Technometrics*, 34(1), 46–53.
11. Rieth, C.A., Amsel, B.D., Tran, R., Cook, M.B. (2017). Additional Tennessee Eastman process simulation data for anomaly detection evaluation. Harvard Dataverse.
12. Kitchin, J. *tennessee-eastman-profbraatz* – Python Tennessee Eastman simulator. https://github.com/jkitchin/tennessee-eastman-profbraatz
