"""
Unsupervised fault detectors for the Tennessee Eastman Process.

All detectors are trained on NORMAL data only and return, for any run, one or
more monitoring statistics per sample. They never receive the fault label.

  PCA       static PCA, Hotelling T2 + Q (SPE)
  DPCA      dynamic PCA (Ku et al., 1995) on time-lagged data, T2 + Q
  CVA       canonical variate analysis (Russell et al., 2000), Ts2, Tr2, Q
  CVA-EWMA  CVA statistics passed through an EWMA filter (small-fault channel)
  DAE       dynamic autoencoder (MLP, normal data only), reconstruction SPE

Model orders are chosen from the training data only:
  * lag l          : small-sample AIC (AICc) of a vector-ARX model (Russell 2000)
  * PCs (PCA/DPCA) : Horn's parallel analysis (Ku et al. 1995)
  * CVA states k   : Larimore's AIC for the state order (one-step prediction
                     error of the CVA state-space model + parameter penalty)
"""
from __future__ import annotations

import numpy as np
from scipy import stats

# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------


def lag_matrix(X: np.ndarray, l: int) -> np.ndarray:
    """Rows [x_t, x_{t-1}, ..., x_{t-l+1}] for t = l-1 .. n-1  -> (n-l+1, m*l)."""
    n = X.shape[0]
    if n < l:
        return np.empty((0, X.shape[1] * l))
    return np.hstack([X[l - 1 - j:n - j] for j in range(l)])


class Scaler:
    """Autoscaling with statistics of the normal training data; drops constant columns."""

    def fit(self, X: np.ndarray, names=None):
        self.mu = X.mean(0)
        self.sd = X.std(0, ddof=1)
        self.keep = self.sd > 1e-8 * np.maximum(1.0, np.abs(self.mu))
        self.names = None if names is None else [n for n, k in zip(names, self.keep) if k]
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        return ((X - self.mu) / np.where(self.keep, self.sd, 1.0))[:, self.keep]


def select_lag_aicc(runs, max_lag=6):
    """Vector-ARX order by small-sample AIC (Hurvich & Tsai), as in Russell et al. (2000).
    runs: list of scaled (n_i, m) arrays. Same effective samples for every candidate."""
    m = runs[0].shape[1]
    scores = {}
    for l in range(1, max_lag + 1):
        Ys, Zs = [], []
        for X in runs:
            past = lag_matrix(X[:-1], l)              # [x_{t-1} .. x_{t-l}]
            past = past[max_lag - l:]                 # align to a common start
            Ys.append(X[max_lag:])
            Zs.append(past)
        Y, Z = np.vstack(Ys), np.vstack(Zs)
        Z = np.hstack([Z, np.ones((len(Z), 1))])
        B, *_ = np.linalg.lstsq(Z, Y, rcond=None)
        E = Y - Z @ B
        n, k = len(Y), Z.shape[1]
        S = E.T @ E / n
        sign, logdet = np.linalg.slogdet(S + 1e-12 * np.eye(m))
        scores[l] = n * logdet + n * m * (n + k) / max(n - k - m - 1, 1)
    best = min(scores, key=scores.get)
    return best, scores


def parallel_analysis(eigvals, n, m, reps=20, seed=0):
    """Horn's parallel analysis: keep components whose eigenvalue exceeds the mean
    eigenvalue of uncorrelated Gaussian data of the same size (correlation matrix)."""
    rng = np.random.default_rng(seed)
    ref = np.zeros(m)
    for _ in range(reps):
        R = rng.standard_normal((n, m))
        R = (R - R.mean(0)) / R.std(0, ddof=1)
        ref += np.sort(np.linalg.eigvalsh(R.T @ R / (n - 1)))[::-1]
    ref /= reps
    a = int(np.sum(np.cumprod(eigvals > ref)))      # first crossing
    return max(a, 1), ref


def jackson_mudholkar(res_eig, alpha=0.01):
    """Q (SPE) control limit (Jackson & Mudholkar, 1979)."""
    t1, t2, t3 = (np.sum(res_eig ** i) for i in (1, 2, 3))
    h0 = 1 - 2 * t1 * t3 / (3 * t2 ** 2)
    ca = stats.norm.ppf(1 - alpha)
    return t1 * (ca * np.sqrt(2 * t2 * h0 ** 2) / t1 + 1 + t2 * h0 * (h0 - 1) / t1 ** 2) ** (1 / h0)


def box_limit(train_stat, alpha=0.01):
    """g * chi2_h approximation (Box, 1954) from the training mean/variance of a statistic."""
    mu, var = np.mean(train_stat), np.var(train_stat)
    g, h = var / (2 * mu), 2 * mu ** 2 / var
    return g * stats.chi2.ppf(1 - alpha, h)


def t2_limit(a, n, alpha=0.01):
    return a * (n - 1) * (n + 1) / (n * (n - a)) * stats.f.ppf(1 - alpha, a, n - a)


# ----------------------------------------------------------------------------
# detectors
# ----------------------------------------------------------------------------


class PCADetector:
    """Static (lags=1) or dynamic (lags>1) PCA with T2 and Q statistics."""

    def __init__(self, lags=1, n_pc=None, name=None):
        self.lags, self.n_pc = lags, n_pc
        self.name = name or ("PCA" if lags == 1 else "DPCA")
        self.stat_names = ["T2", "Q"]

    def _lag(self, X):
        return lag_matrix(X, self.lags)

    def fit(self, runs):
        Z = np.vstack([self._lag(X) for X in runs])
        self.mu = Z.mean(0)
        self.sd = Z.std(0, ddof=1)
        Zs = (Z - self.mu) / self.sd
        n, m = Zs.shape
        S = Zs.T @ Zs / (n - 1)
        lam, P = np.linalg.eigh(S)
        idx = np.argsort(lam)[::-1]
        self.lam_all, P = np.clip(lam[idx], 1e-12, None), P[:, idx]
        if self.n_pc is None:
            self.n_pc, _ = parallel_analysis(self.lam_all, n, m)
        a = self.n_pc
        self.P, self.lam = P[:, :a], self.lam_all[:a]
        self.n_train = n
        self.theory = {"T2": t2_limit(a, n), "Q": jackson_mudholkar(self.lam_all[a:])}
        self.train_stats = self.statistics_lagged(Zs)
        return self

    def statistics_lagged(self, Zs):
        T = Zs @ self.P
        T2 = np.sum(T ** 2 / self.lam, axis=1)
        R = Zs - T @ self.P.T
        Q = np.sum(R ** 2, axis=1)
        return {"T2": T2, "Q": Q}

    def statistics(self, X):
        Zs = (self._lag(X) - self.mu) / self.sd
        return self.statistics_lagged(Zs)

    def describe(self):
        return dict(lags=self.lags, inputs=int(self.P.shape[0]), components=int(self.n_pc),
                    variance_explained=float(self.lam.sum() / self.lam_all.sum()))


class CVADetector:
    """Canonical variate analysis monitoring (Russell, Chiang & Braatz, 2000).

    past   p_t = [x_t, x_{t-1}, ..., x_{t-l+1}]       (available at time t)
    future f_t = [x_{t+1}, ..., x_{t+l}]              (training only)
    H = Spp^-1/2 Spf Sff^-1/2 = U S V',  J = U' Spp^-1/2
    Ts2 = ||J_k p||^2,  Tr2 = ||J_q p||^2,  Q = ||(I - J_k' J_k) p||^2

    A small ridge term is added to Spp before the inverse square root; this
    addresses the over-sensitivity of Tr2 to tiny eigenvalues that Russell et
    al. reported (high false-alarm rate with theoretical limits).
    """

    def __init__(self, lags=3, n_states=None, ridge=1e-3, name="CVA"):
        self.l, self.k, self.ridge, self.name = lags, n_states, ridge, name
        self.stat_names = ["Ts2", "Tr2", "Q"]

    @staticmethod
    def _inv_sqrt(S, ridge):
        w, V = np.linalg.eigh(S + ridge * np.trace(S) / len(S) * np.eye(len(S)))
        return (V / np.sqrt(w)) @ V.T

    def fit(self, runs, seed=0):
        l = self.l
        Ps, Fs = [], []
        for X in runs:
            L = lag_matrix(X, l)                    # row r -> time t = r + l - 1
            fut = lag_matrix(X[::-1], l)[::-1]      # row -> [x_t .. x_{t+l-1}] reversed order
            # past at t: L[t-l+1]; future at t: [x_{t+1}..x_{t+l}] = fut row for start t+1
            n = X.shape[0]
            ts = np.arange(l - 1, n - l)
            Ps.append(L[ts - (l - 1)])
            Fs.append(fut[ts + 1])
        P, F = np.vstack(Ps), np.vstack(Fs)
        self.mp, self.mf = P.mean(0), F.mean(0)
        P0, F0 = P - self.mp, F - self.mf
        n = len(P0)
        Spp, Sff, Spf = P0.T @ P0 / (n - 1), F0.T @ F0 / (n - 1), P0.T @ F0 / (n - 1)
        Rp, Rf = self._inv_sqrt(Spp, self.ridge), self._inv_sqrt(Sff, self.ridge)
        U, s, _ = np.linalg.svd(Rp @ Spf @ Rf)
        self.sv = s
        self.J = U.T @ Rp
        if self.k is None:
            self.k, self.aic = self._order_aic(P0, F0[:, :runs[0].shape[1]])
        k = self.k
        self.Jk, self.Jq = self.J[:k], self.J[k:]
        self.Mres = np.eye(self.J.shape[1]) - self.Jk.T @ self.Jk
        self.n_train, self.q = n, self.J.shape[0] - k
        self.train_stats = self._stats(P0)
        self.theory = {"Ts2": t2_limit(k, n), "Tr2": t2_limit(self.q, n),
                       "Q": box_limit(self.train_stats["Q"])}
        return self

    def _order_aic(self, P0, Y1):
        """State order by Larimore's AIC: one-step-ahead prediction of y_{t+1}
        from the first k CVA states, penalised by the number of state-space
        parameters M_k = 2 m k + m (m + 1) / 2, with small-sample correction."""
        Z = P0 @ self.J.T
        n, m = Y1.shape
        Qz, _ = np.linalg.qr(Z)                 # nested least squares via one QR
        G = Qz.T @ Y1                           # row i = projection on i-th direction
        EE = Y1.T @ Y1
        aic = {}
        for k in range(1, Z.shape[1] + 1):
            EE = EE - np.outer(G[k - 1], G[k - 1])
            _, logdet = np.linalg.slogdet(EE / n + 1e-12 * np.eye(m))
            Mk = 2 * m * k + m * (m + 1) / 2
            f = n / max(n - (Mk / m + (m + 1) / 2), 1.0)
            aic[k] = n * logdet + 2 * f * Mk
        return min(aic, key=aic.get), aic

    def _stats(self, P0):
        Zk, Zq = P0 @ self.Jk.T, P0 @ self.Jq.T
        R = P0 @ self.Mres.T
        return {"Ts2": np.sum(Zk ** 2, 1), "Tr2": np.sum(Zq ** 2, 1), "Q": np.sum(R ** 2, 1)}

    def statistics(self, X):
        return self._stats(lag_matrix(X, self.l) - self.mp)

    def describe(self):
        return dict(lags=self.l, past_dim=int(self.J.shape[1]), states=int(self.k),
                    residual_dim=int(self.q), ridge=self.ridge,
                    top_canonical_correlations=[round(float(v), 3) for v in self.sv[:5]])


class EWMAWrapper:
    """Filters every statistic of a base detector with an EWMA (lambda).
    The filter starts from the training mean of each statistic."""

    def __init__(self, base, lam=0.2, name=None):
        self.base, self.lam = base, lam
        self.name = name or f"{base.name}-EWMA"
        self.stat_names = base.stat_names

    def fit(self, runs):
        self.init = {s: float(np.mean(v)) for s, v in self.base.train_stats.items()}
        self.theory = None          # no closed-form limit for EWMA-filtered T2/Q
        return self

    def statistics(self, X):
        out = {}
        for s, v in self.base.statistics(X).items():
            y = np.empty_like(v)
            prev = self.init[s]
            for i, x in enumerate(v):
                prev = self.lam * x + (1 - self.lam) * prev
                y[i] = prev
            out[s] = y
        return out

    def describe(self):
        return dict(base=self.base.name, ewma_lambda=self.lam)


class DynamicAutoencoder:
    """MLP autoencoder on the time-lagged (DPCA-style) input, trained on normal data
    only; monitoring statistic = squared reconstruction error (SPE)."""

    def __init__(self, lags=2, bottleneck=None, hidden=96, seed=0, name="DAE"):
        self.l, self.b, self.h, self.seed, self.name = lags, bottleneck, hidden, seed, name
        self.stat_names = ["SPE"]

    def fit(self, runs, n_pc_hint=20):
        from sklearn.neural_network import MLPRegressor
        Z = np.vstack([lag_matrix(X, self.l) for X in runs])
        self.mu, self.sd = Z.mean(0), Z.std(0, ddof=1)
        Zs = (Z - self.mu) / self.sd
        if self.b is None:
            self.b = n_pc_hint
        self.model = MLPRegressor(hidden_layer_sizes=(self.h, self.b, self.h),
                                  activation="tanh", alpha=1e-3, learning_rate_init=1e-3,
                                  batch_size=64, max_iter=200, early_stopping=True,
                                  validation_fraction=0.15, n_iter_no_change=25,
                                  random_state=self.seed)
        self.model.fit(Zs, Zs)
        self.train_stats = {"SPE": np.sum((Zs - self.model.predict(Zs)) ** 2, 1)}
        self.theory = {"SPE": box_limit(self.train_stats["SPE"])}
        return self

    def statistics(self, X):
        Zs = (lag_matrix(X, self.l) - self.mu) / self.sd
        return {"SPE": np.sum((Zs - self.model.predict(Zs)) ** 2, 1)}

    def describe(self):
        return dict(lags=self.l, architecture=f"{len(self.mu)}-{self.h}-{self.b}-{self.h}-{len(self.mu)}",
                    activation="tanh", epochs=int(self.model.n_iter_),
                    best_val_score=float(getattr(self.model, "best_validation_score_", np.nan)))


# ----------------------------------------------------------------------------
# alarm limits and decision rule
# ----------------------------------------------------------------------------


def calibrate_limits(cal_stats: dict, target=0.01):
    """Empirical limits from independent normal calibration data.
    All statistics of one detector use the same quantile level q, found by
    bisection so that the COMBINED alarm rate (any statistic above its limit)
    on the calibration data equals `target`."""
    names = list(cal_stats)
    lo, hi = 1 - target, 1.0
    for _ in range(50):
        q = 0.5 * (lo + hi)
        lim = {s: np.quantile(cal_stats[s], q) for s in names}
        rate = np.mean(np.any([cal_stats[s] > lim[s] for s in names], axis=0))
        if rate > target:
            lo = q
        else:
            hi = q
    q = hi
    return {s: float(np.quantile(cal_stats[s], q)) for s in names}, q


def alarms(stat: dict, limits: dict) -> np.ndarray:
    return np.any([stat[s] > limits[s] for s in limits], axis=0)


def first_persistent(alarm: np.ndarray, start: int, run=6):
    """Index of the first sample >= start that begins `run` consecutive alarms (Russell 2000)."""
    c = 0
    for i in range(start, len(alarm)):
        c = c + 1 if alarm[i] else 0
        if c == run:
            return i - run + 1
    return None


def count_persistent_events(alarm: np.ndarray, run=6):
    """Number of separate episodes with >= `run` consecutive alarms."""
    events, c = 0, 0
    for a in alarm:
        c = c + 1 if a else 0
        if c == run:
            events += 1
    return events
