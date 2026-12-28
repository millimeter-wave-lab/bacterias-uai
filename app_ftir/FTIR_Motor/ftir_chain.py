
"""Réplica en Python del motor de preprocesamiento del dashboard (dashboard_ftir/src/core.js).
Mismas definiciones: SG por tramo contiguo (modo interp, delta = espaciado mediano del tramo),
líneas base por tramo, normalizaciones SNV/L2/área/min-max/amida I/MSC/EMSC."""
import numpy as np
from scipy.signal import savgol_filter

def parse_ranges(s):
    out = []
    for part in str(s).replace(';', ',').split(','):
        part = part.strip()
        if not part: continue
        a, b = [float(v) for v in part.replace('–', '-').split('-')]
        out.append((min(a, b), max(a, b)))
    return out

def segments_of(orig):
    segs, a = [], 0
    for i in range(1, len(orig) + 1):
        if i == len(orig) or orig[i] - orig[i - 1] > 1:
            segs.append((a, i)); a = i
    return segs

def median_spacing(x, a, b):
    d = np.sort(np.abs(np.diff(x[a:b])))
    return d[len(d) >> 1] if len(d) else 1.0

def rubber_band(x, y):
    idx = []
    for i in range(len(x)):
        while len(idx) >= 2:
            a, b = idx[-2], idx[-1]
            cross = (x[b] - x[a]) * (y[i] - y[a]) - (y[b] - y[a]) * (x[i] - x[a])
            if cross <= 0: idx.pop()
            else: break
        idx.append(i)
    base = np.zeros(len(x))
    for k in range(len(idx) - 1):
        a, b = idx[k], idx[k + 1]
        base[a:b + 1] = y[a] + (y[b] - y[a]) * (x[a:b + 1] - x[a]) / (x[b] - x[a])
    return base

def poly_basis(x, order):
    mn, mx = x.min(), x.max(); c = (mx + mn) / 2; hw = (mx - mn) / 2 or 1.0
    return np.vstack([((x - c) / hw) ** j for j in range(order + 1)])

def modpoly(x, y, order, max_iter=100, tol=1e-3):
    B = poly_basis(x, order); yy = y.copy(); fit = np.zeros(len(x))
    for it in range(max_iter):
        c = np.linalg.solve(B @ B.T, B @ yy); nf = c @ B
        num = np.sum((nf - fit) ** 2); den = np.sum(fit ** 2); fit = nf
        yy = np.minimum(yy, fit)
        if it > 0 and np.sqrt(num / (den or 1)) < tol: break
    return fit

def baseline_seg(x, Y, method, order=3):
    n = Y.shape[1]
    if method == 'linear':
        m = (Y[:, -1] - Y[:, 0]) / (x[-1] - x[0])
        return Y - (Y[:, [0]] + m[:, None] * (x[None, :] - x[0]))
    if method == 'offset': return Y - Y.min(axis=1, keepdims=True)
    if method == 'rubber':
        if n <= 2: return Y.copy()
        return np.vstack([y - rubber_band(x, y) for y in Y])
    if method == 'modpoly': return np.vstack([y - modpoly(x, y, order) for y in Y])
    return Y.copy()

def normalize(X, x, method, order=2, ref=None):
    """ref: espectro de referencia para MSC/EMSC (por defecto la media de X, como el dashboard)."""
    if method in (None, 'none'): return X.copy()
    if method in ('msc', 'emsc'):
        ref = X.mean(axis=0) if ref is None else ref
        poly = poly_basis(x, order)[1:] if method == 'emsc' else np.zeros((0, len(x)))
        A = np.vstack([np.ones(len(x)), ref, poly]).T          # p x k
        G = np.linalg.solve(A.T @ A, A.T)                       # k x p
        C = X @ G.T                                             # n x k
        b = np.where(C[:, 1] == 0, 1.0, C[:, 1])
        resid = X - C[:, [0]] - (C[:, 2:] @ poly if poly.shape[0] else 0)
        return resid / b[:, None]
    out = X.copy()
    if method == 'snv':
        sd = X.std(axis=1, ddof=1); sd[sd == 0] = 1
        return (X - X.mean(axis=1, keepdims=True)) / sd[:, None]
    if method == 'l2':
        nm = np.sqrt((X ** 2).sum(axis=1)); nm[nm == 0] = 1; return X / nm[:, None]
    if method == 'area':
        a = np.abs(X).sum(axis=1); a[a == 0] = 1; return X / a[:, None]
    if method == 'minmax':
        lo = X.min(axis=1, keepdims=True); hi = X.max(axis=1, keepdims=True); d = hi - lo; d[d == 0] = 1
        return (X - lo) / d
    if method == 'amide1':
        m = (x >= 1600) & (x <= 1700)
        hi = X[:, m].max(axis=1) if m.any() else np.ones(len(X)); hi = np.where((hi == 0) | ~np.isfinite(hi), 1, hi)
        return X / hi[:, None]
    raise ValueError(method)

def preprocess_blocks(xfull, Y, blocks, defer_ref=False):
    """blocks: lista de {type, params} como en el dashboard. Devuelve x, X, orig, y la lista de pasos
    pendientes (si defer_ref=True, MSC/EMSC no se aplican: se aplican por pliegue con referencia de entrenamiento)."""
    x = np.asarray(xfull, float); X = np.asarray(Y, float).copy(); orig = np.arange(len(x)); pending = []
    for b in blocks:
        if b.get('enabled') is False: continue
        p = b.get('params', {}); t = b['type']
        if t == 'crop':
            rng = parse_ranges(p['ranges']); inr = np.zeros(len(x), bool)
            for a, c in rng: inr |= (x >= a) & (x <= c)
            keep = ~inr if p.get('mode') == 'drop' else inr
            if keep.sum() < 10: raise ValueError('recorte < 10 puntos')
            x, orig, X = x[keep], orig[keep], X[:, keep]
        elif t == 'sg':
            out = np.zeros_like(X)
            for a, c in segments_of(orig):
                if c - a < p['window']: raise ValueError('tramo menor que la ventana SG')
                out[:, a:c] = savgol_filter(X[:, a:c], p['window'], p['poly'], deriv=p['deriv'],
                                            delta=median_spacing(x, a, c), axis=1, mode='interp')
            X = out
        elif t == 'baseline':
            out = np.zeros_like(X)
            for a, c in segments_of(orig):
                out[:, a:c] = baseline_seg(x[a:c], X[:, a:c], p['method'], p.get('order', 3))
            X = out
        elif t == 'norm':
            if defer_ref and p['method'] in ('msc', 'emsc'): pending.append(p)
            else: X = normalize(X, x, p['method'], p.get('order', 2))
        else:
            raise ValueError(t)
    return x, X, orig, pending
