"""Corrección de vapor de agua, sin etiquetas (versión de referencia en Python; el dashboard la replica en core.js).
pasa-altos D = I - SG(11,3); por banda: carga l = 1er vector singular (sin centrar) de D·Y, amplitud a = hp·l,
vapor v = pinv(D[banda, banda±40 cm-1], rcond=3e-2) @ l; corregido = Y - a v."""
import numpy as np
from scipy.signal import savgol_filter
BANDS = ((1300, 1900), (3500, 3900)); MARGIN = 40; RCOND = 3e-2

def hp_operator(n):
    return np.eye(n) - savgol_filter(np.eye(n), 11, 3)

def vapor_fit(Y, x, bands=BANDS, margin=MARGIN, rcond=RCOND):
    N = len(x); D = hp_operator(N); hp = (D @ Y.T).T; comps = []
    for a, b in bands:
        m = (x >= a) & (x <= b)
        U, S, Vt = np.linalg.svd(hp[:, m], full_matrices=False); l = Vt[0]
        rows = np.where(m)[0]; cols = np.where((x >= a - margin) & (x <= b + margin))[0]
        v = np.zeros(N); v[cols] = np.linalg.lstsq(D[np.ix_(rows, cols)], l, rcond=rcond)[0]
        comps.append(dict(m=m, l=l, v=v, ev=float(S[0] ** 2 / np.sum(S ** 2))))
    return comps

def vapor_apply(Y, comps, x):
    D = hp_operator(len(x)); hp = (D @ Y.T).T; Yc = Y.copy(); amps = []
    for c in comps:
        a = hp[:, c['m']] @ c['l']; Yc -= np.outer(a, c['v']); amps.append(a)
    return Yc, amps
