import math
import numpy as np

NC = 14
DEG = 3
N_KNOTS = NC + DEG + 1
N_INT = N_KNOTS - 2 * (DEG + 1)
KNOTS = np.concatenate([np.zeros(DEG + 1), np.linspace(0.0, 1.0, N_INT + 2)[1:-1], np.ones(DEG + 1)])
UK, MULTS = np.unique(np.round(KNOTS, 12), return_counts=True)
MULTS = [int(c) for c in MULTS]
UK_LIST = [float(v) for v in UK]

def basis_only(ts, p, n_ctrl):
    ts = np.where(np.isclose(ts, 1.0), 1.0 - 1e-12, ts)
    M = len(ts)
    N = np.zeros((M, len(KNOTS) - 1))
    for j in range(len(KNOTS) - 1):
        N[:, j] = ((ts >= KNOTS[j]) & (ts < KNOTS[j + 1])).astype(float)
    for k in range(1, p + 1):
        Nn = np.zeros((M, len(KNOTS) - 1 - k))
        for j in range(len(KNOTS) - 1 - k):
            d1 = KNOTS[j + k] - KNOTS[j]
            d2 = KNOTS[j + k + 1] - KNOTS[j + 1]
            a = (ts - KNOTS[j]) / d1 if d1 > 1e-12 else np.zeros(M)
            b = (KNOTS[j + k + 1] - ts) / d2 if d2 > 1e-12 else np.zeros(M)
            Nn[:, j] = a * N[:, j] + b * N[:, j + 1]
        N = Nn
    return N

def basis_and_derivs(ts, n_ctrl=NC):
    ts = np.asarray(ts, dtype=float)
    N0 = basis_only(ts, DEG, n_ctrl)
    N0[np.isclose(ts, 1.0), :] = 0.0
    N0[np.isclose(ts, 1.0), -1] = 1.0
    Nm1 = basis_only(ts, DEG - 1, n_ctrl)
    D1 = np.zeros((len(ts), n_ctrl))
    for i in range(n_ctrl):
        d1 = KNOTS[i + DEG] - KNOTS[i]
        d2 = KNOTS[i + DEG + 1] - KNOTS[i + 1]
        if d1 > 1e-12 and i < Nm1.shape[1]:
            D1[:, i] += DEG * Nm1[:, i] / d1
        if d2 > 1e-12 and i + 1 < Nm1.shape[1]:
            D1[:, i] -= DEG * Nm1[:, i + 1] / d2
    Nm2 = basis_only(ts, DEG - 2, n_ctrl)
    Dm1 = np.zeros((len(ts), Nm1.shape[1]))
    for i in range(Nm1.shape[1]):
        d1 = KNOTS[i + DEG - 1] - KNOTS[i]
        d2 = KNOTS[i + DEG] - KNOTS[i + 1]
        if d1 > 1e-12 and i < Nm2.shape[1]:
            Dm1[:, i] += (DEG - 1) * Nm2[:, i] / d1
        if d2 > 1e-12 and i + 1 < Nm2.shape[1]:
            Dm1[:, i] -= (DEG - 1) * Nm2[:, i + 1] / d2
    D2 = np.zeros((len(ts), n_ctrl))
    for i in range(n_ctrl):
        d1 = KNOTS[i + DEG] - KNOTS[i]
        d2 = KNOTS[i + DEG + 1] - KNOTS[i + 1]
        t1 = DEG * Dm1[:, i] / d1 if (d1 > 1e-12 and i < Dm1.shape[1]) else 0.0
        t2 = DEG * Dm1[:, i + 1] / d2 if (d2 > 1e-12 and i + 1 < Dm1.shape[1]) else 0.0
        D2[:, i] = t1 - t2
    return N0, D1, D2

def exact_length_quad(ctrl):
    # Gauss-Legendre 32 pts per nonzero knot span -> exact arc length to ~1e-12 mm
    uk = np.unique(np.round(KNOTS, 12))
    gx, gw = np.polynomial.legendre.leggauss(32)
    ts_all = []; w_all = []
    for a, b in zip(uk[:-1], uk[1:]):
        if b - a < 1e-11:
            continue
        ts_all.extend(0.5 * (b - a) * gx + 0.5 * (a + b))
        w_all.extend(0.5 * (b - a) * gw)
    ts_q = np.array(ts_all); w_q = np.array(w_all)
    _, D1, _ = basis_and_derivs(ts_q)
    v = D1 @ ctrl
    sp = np.sqrt(v[:, 0] ** 2 + v[:, 1] ** 2)
    return float(np.sum(w_q * sp))
