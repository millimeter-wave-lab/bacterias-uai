"""Estadística por preparación: lo que el dashboard no hace y es lo que decide si algo se separa.

Las seis funciones de cálculo son copia literal de `analisis_escenarios_por_dia/esc_motor.py` del
repositorio microorganismos-uai (pca_scores, dist_mat, silhouette_batch, perm_labels,
n_distinct_labelings, lopo_ba). No se reescriben: así la app da las mismas cifras que las tablas ya
publicadas, y `pruebas/prueba_estadistica.py` lo comprueba contra esc2_resumen.csv.

Las reglas del proyecto que se respetan aquí:
  - la unidad independiente es la PREPARACIÓN (fecha, clase, concentración, portaobjetos, medio);
    las réplicas son espectros del mismo tubo y no cuentan como muestras distintas;
  - las etiquetas se permutan ENTRE PREPARACIONES, nunca entre espectros;
  - si el p mínimo alcanzable con esas preparaciones es mayor que 0,05, el escenario NO es evaluable
    y no se informa ningún p: no hay potencia para verlo, y más réplicas no lo arreglan.
"""

import math

import numpy as np


# ---------- copias literales de esc_motor.py ----------

def pca_scores(X, k=3):
    Xc = X.astype(np.float64) - X.mean(0)
    U, S, Vt = np.linalg.svd(Xc, full_matrices=False)
    k = min(k, len(S))
    return U[:, :k] * S[:k], (S ** 2) / max((S ** 2).sum(), 1e-300)


def dist_mat(Z):
    sq = (Z ** 2).sum(1)
    D2 = sq[:, None] + sq[None, :] - 2 * Z @ Z.T
    np.maximum(D2, 0, out=D2)
    return np.sqrt(D2)


def silhouette_batch(D, labs, K):
    """labs: (P, n) enteros 0..K-1. Devuelve silueta media (P,)."""
    P, n = labs.shape
    L = np.zeros((P, n, K), np.float64)
    L[np.arange(P)[:, None], np.arange(n)[None, :], labs] = 1.0
    S = np.einsum('ij,pjk->pik', D, L)
    nk = L.sum(1)
    own = np.take_along_axis(nk, labs, axis=1)
    a = np.take_along_axis(S, labs[:, :, None], axis=2)[:, :, 0] / np.maximum(own - 1, 1)
    M = S / np.maximum(nk[:, None, :], 1)
    M = np.where(nk[:, None, :] > 0, M, np.inf)
    M[np.arange(P)[:, None], np.arange(n)[None, :], labs] = np.inf
    b = M.min(2)
    s = (b - a) / np.maximum(np.maximum(a, b), 1e-300)
    s = np.where(own > 1, s, 0.0)
    return s.mean(1)


def perm_labels(ylab_idx, unit_idx, ul, P, rng):
    """Permuta las etiquetas de clase entre unidades. ul: etiqueta de cada unidad."""
    U = len(ul)
    perm = np.argsort(rng.random((P, U)), axis=1)
    out = ul[perm][:, unit_idx]
    return np.vstack([ylab_idx[None, :], out])              # la fila 0 es lo observado


def n_distinct_labelings(ul, K):
    U = len(ul)
    cnt = np.bincount(ul, minlength=K)
    return math.exp(math.lgamma(U + 1) - sum(math.lgamma(c + 1) for c in cnt))


def lopo_ba(Z, y, groups):
    """Exactitud balanceada dejando fuera una preparación — LDA con encogimiento."""
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis as LDA
    pred = np.full(len(y), -1)
    for g in np.unique(groups):
        te = groups == g
        tr = ~te
        if len(np.unique(y[tr])) < len(np.unique(y)):
            pred[te] = -2
            continue
        try:
            m = LDA(solver='lsqr', shrinkage='auto').fit(Z[tr], y[tr])
            pred[te] = m.predict(Z[te])
        except Exception:
            pred[te] = -2
    ks = np.unique(y)
    rec = [np.mean(pred[y == k] == k) for k in ks]
    return float(np.mean(rec))


# ---------- lo propio de la app ----------

SIN_CONCENTRACION = ('Blanco', 'Jugo de pollo')


def preparacion(ficha):
    """La unidad independiente, igual que units_of de esc_motor: blancos y jugo, uno por fecha y montaje."""
    tipo = (ficha.get('tipo') or '').strip()
    conc = '' if tipo in SIN_CONCENTRACION else str(ficha.get('conc_log10_nominal') or '').strip()
    return '|'.join([str(ficha.get('fecha') or '')[:10], tipo, conc,
                     str(ficha.get('portaobjetos') or ''), str(ficha.get('medio') or '')])


def n_particiones(ul, K):
    """Asignaciones distintas de clases a preparaciones.

    Dos clases del mismo tamaño son intercambiables: repartir 4 y 4 y llamarlas al revés es la misma
    partición, así que cuentan una sola vez. Es la corrección que hace esc_motor2.evaluate, y sin ella
    el p mínimo sale la mitad de lo que es, es decir, demasiado optimista.
    """
    from collections import Counter

    nd = n_distinct_labelings(ul, K)
    for _tamano, repetidas in Counter(np.bincount(ul, minlength=K)).items():
        nd /= math.factorial(repetidas)
    return nd


def _canonica(etiquetas, K):
    """Clave de una partición, insensible a intercambiar clases del mismo tamaño."""
    grupos = [tuple(np.where(etiquetas == k)[0]) for k in range(K)]
    return tuple(sorted(grupos, key=lambda g: (len(g), g)))


def enumerar_o_muestrear(ul, K, limite=3000):
    """Las asignaciones a usar: todas si son pocas, si no un muestreo. Devuelve (matriz, exacto, nd)."""
    nd = n_particiones(ul, K)
    if nd <= limite:
        from itertools import permutations

        vistas = set()
        filas = []
        for p in permutations(range(len(ul))):
            etiquetas = ul[list(p)]
            clave = _canonica(etiquetas, K)
            if clave in vistas:
                continue
            vistas.add(clave)
            filas.append(etiquetas.copy())
        return np.array(filas), True, nd
    return None, False, nd


def analizar(X, grupos, preparaciones, k_pc=3, P=2000, semilla=1, limite_exacto=3000):
    """Silueta observada, p por permutación entre preparaciones y si el escenario es evaluable.

    X: matriz ya preprocesada (espectros × puntos). grupos: la clase de cada espectro.
    preparaciones: la preparación de cada espectro (las réplicas comparten preparación).
    """
    X = np.asarray(X, float)
    clases = sorted(set(grupos))
    K = len(clases)
    if K < 2:
        raise ValueError('hacen falta al menos dos clases')
    yi = np.array([clases.index(v) for v in grupos])
    uk = sorted(set(preparaciones))
    uidx = np.array([uk.index(u) for u in preparaciones])
    ul = np.array([yi[uidx == j][0] for j in range(len(uk))])
    for j in range(len(uk)):
        if len(set(yi[uidx == j])) > 1:
            raise ValueError(f'la preparación {uk[j]} tiene espectros de más de una clase')

    por_clase = np.bincount(ul, minlength=K)
    exactas, exacto, nd = enumerar_o_muestrear(ul, K, limite_exacto)
    p_min = 1.0/nd if nd > 0 else 1.0

    Z, evr = pca_scores(X, 5)
    D = dist_mat(Z[:, :min(k_pc, Z.shape[1])])
    if exacto:
        etiquetas = exactas[:, uidx]
        observada = np.array([yi])
        sil_todas = silhouette_batch(D, np.vstack([observada, etiquetas]), K)
        sil = float(sil_todas[0])
        nulo = sil_todas[1:]
        n_asignaciones = len(etiquetas)
    else:
        rng = np.random.default_rng(semilla)
        PL = perm_labels(yi, uidx, ul, P, rng)
        sil_todas = silhouette_batch(D, PL, K)
        sil = float(sil_todas[0])
        nulo = sil_todas[1:]
        n_asignaciones = P

    p = float((1 + (nulo >= sil - 1e-12).sum())/(len(nulo) + 1))
    return dict(clases=clases, K=K, n_espectros=len(X), preparaciones=uk,
                preparaciones_por_clase={clases[k]: int(por_clase[k]) for k in range(K)},
                n_asignaciones_posibles=nd, p_min=p_min, evaluable=p_min <= 0.05,
                silueta=sil, p=p, p_exacto=exacto, n_usadas=n_asignaciones,
                nulo_q95=float(np.quantile(nulo, 0.95)) if len(nulo) else float('nan'),
                varianza=evr[:3], yi=yi, uidx=uidx, ul=ul, Z=Z)


def clasificar(Z, yi, uidx, ul):
    """Exactitud balanceada dejando fuera una preparación entera, más la del azar."""
    K = len(set(yi))
    por_clase = np.bincount(ul, minlength=K)
    if (por_clase < 2).any():
        return dict(posible=False, motivo='alguna clase tiene una sola preparación: al dejarla fuera '
                                          'no queda nada de esa clase con que entrenar')
    ba = lopo_ba(Z[:, :3], yi, uidx)
    return dict(posible=True, ba=ba, azar=1.0/K)
