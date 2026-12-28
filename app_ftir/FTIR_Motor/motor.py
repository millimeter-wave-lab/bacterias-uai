"""PCA, separación y elipses sobre la cadena de preprocesamiento del proyecto.

El preprocesamiento no se reimplementa: usa ftir_chain.py, que es copia literal del que emplean los
análisis de microorganismos-uai y réplica del core.js del dashboard. pruebas/prueba_motor.py comprueba
que la copia no se ha quedado atrás.
"""

from dataclasses import dataclass

import numpy as np

from FTIR_Motor import ftir_chain as fc
from FTIR_Motor import ftir_vapor as fv


# Las cadenas con nombre del proyecto. D es la de referencia, fijada de antemano para ST vs EC.
CADENAS = {
    'D': dict(etiqueta='D · SG(11,3) 2ª derivada → SNV, 1900–900',
              sg=(11, 3, 2), norm='snv', rango='1900-900'),
    'A': dict(etiqueta='A · SG(15,3) 1ª derivada → SNV, 1700–1600',
              sg=(15, 3, 1), norm='snv', rango='1700-1600'),
    'C': dict(etiqueta='C · SG(11,3) 2ª derivada → MSC, 1800–900',
              sg=(11, 3, 2), norm='msc', rango='1800-900'),
    'F': dict(etiqueta='F · SG(11,3) 2ª derivada → SNV, 1800–1300',
              sg=(11, 3, 2), norm='snv', rango='1800-1300'),
}
VENTANAS = ('1900-900', '1800-900', '1800-1300', '1700-1600', '1300-1200', '1200-900', '3000-2800')
NORMAS = ('snv', 'l2', 'area', 'msc', 'emsc', 'amide1', 'none')


def bloques(sg, norm, rango, vapor=False):
    """La cadena en el formato de bloques del dashboard: vapor, SG, recorte, normalización."""
    ventana, poli, deriv = sg
    pasos = [{'type': 'vapor', 'params': {}}] if vapor else []
    pasos += [{'type': 'sg', 'params': {'window': ventana, 'poly': poli, 'deriv': deriv}},
              {'type': 'crop', 'params': {'ranges': rango}}]
    if norm and norm != 'none':
        pasos.append({'type': 'norm', 'params': {'method': norm}})
    return pasos


def corregir_vapor(x, Y):
    """Quita el vapor de agua aprendiéndolo del propio conjunto, sin usar etiquetas.

    Se ajusta sobre 1900–1300 y 3900–3500 cm⁻¹ y no toca 1200–900: es el mismo cálculo que usan los
    análisis del proyecto. Necesita varios espectros, porque la carga sale de su primer vector singular.
    """
    Y = np.asarray(Y, float)
    if len(Y) < 3:
        raise ValueError('la corrección de vapor necesita al menos tres espectros')
    comps = fv.vapor_fit(Y, np.asarray(x, float))
    Yc, amps = fv.vapor_apply(Y, comps, np.asarray(x, float))
    return Yc, [c['ev'] for c in comps], amps


def aplicar(x, Y, pasos=None, sg=None, norm=None, rango=None):
    """(x recortado, X procesada). Admite la lista de bloques o la cadena corta sg/norm/rango.

    El bloque 'vapor' se resuelve aquí porque se aprende del conjunto entero; el resto lo hace
    ftir_chain, que es el mismo motor de los análisis y del dashboard.
    """
    if pasos is None:
        pasos = bloques(sg, norm, rango)
    x = np.asarray(x, float)
    X = np.asarray(Y, float)
    resto = []
    for b in pasos:
        if b.get('enabled') is False:
            continue
        if b['type'] == 'vapor':
            X, _ev, _amps = corregir_vapor(x, X)
        else:
            resto.append(b)
    xr, X, _orig, _pend = fc.preprocess_blocks(x, X, resto)
    return xr, X


def describir(b):
    """Una línea para el bloque, como se lee en la lista de la cadena."""
    p = b.get('params', {})
    t = b['type']
    if t == 'vapor':
        return 'corrección de vapor de agua'
    if t == 'sg':
        d = {0: 'suavizado', 1: '1ª derivada', 2: '2ª derivada'}.get(p.get('deriv', 0), 'derivada')
        return f'Savitzky-Golay ({p.get("window")},{p.get("poly")}) · {d}'
    if t == 'crop':
        modo = 'quita' if p.get('mode') == 'drop' else 'deja'
        return f'recorte: {modo} {p.get("ranges")} cm⁻¹'
    if t == 'baseline':
        nombres = {'linear': 'lineal', 'offset': 'desplazamiento', 'rubber': 'banda elástica',
                   'modpoly': f'polinomio de orden {p.get("order", 3)}'}
        return f'línea base {nombres.get(p.get("method"), p.get("method"))}'
    if t == 'norm':
        return f'normalización {p.get("method", "").upper()}'
    return t


@dataclass
class Pca:
    scores: np.ndarray          # n x k
    varianza: np.ndarray        # proporción explicada por componente
    cargas: np.ndarray          # k x p
    media: np.ndarray


def pca(X, k=3):
    """PCA por SVD sobre los datos centrados, como el dashboard."""
    X = np.asarray(X, float)
    k = int(min(k, X.shape[0], X.shape[1]))
    media = X.mean(axis=0)
    C = X - media
    U, S, Vt = np.linalg.svd(C, full_matrices=False)
    total = float((S**2).sum()) or 1.0
    return Pca(scores=U[:, :k]*S[:k], varianza=(S**2/total)[:k], cargas=Vt[:k], media=media)


def separacion(A, B):
    """Distancia entre centroides dividida por la dispersión interna (RMS), el estadístico del proyecto."""
    A, B = np.asarray(A, float), np.asarray(B, float)
    if len(A) < 1 or len(B) < 1 or len(A) + len(B) < 3:
        return float('nan')
    d = np.sqrt((((A - A.mean(0))**2).sum() + ((B - B.mean(0))**2).sum())/(len(A) + len(B) - 2))
    if d == 0:
        return float('inf')
    return float(np.linalg.norm(A.mean(0) - B.mean(0))/d)


def elipse(puntos, sigmas=2.0, n=60):
    """Contorno de covarianza de un grupo, para dibujarlo. None si no hay al menos tres puntos."""
    P = np.asarray(puntos, float)
    if len(P) < 3:
        return None
    centro = P.mean(0)
    cov = np.cov((P - centro).T)
    if not np.all(np.isfinite(cov)):
        return None
    valores, vectores = np.linalg.eigh(cov)
    valores = np.clip(valores, 0, None)
    t = np.linspace(0, 2*np.pi, n)
    circulo = np.vstack([np.cos(t), np.sin(t)])
    return (vectores @ (np.sqrt(valores)[:, None]*sigmas*circulo)).T + centro


def estadisticos_outliers(X, k=3, alpha=0.05):
    """T² de Hotelling y Q (SPE) con los mismos límites que el dashboard.

    Límite de T²: Tracy et al., (n-1)²/n · Beta⁻¹(k/2, (n-k-1)/2; 1-α). Límite de Q: Jackson–Mudholkar.
    Replica core.js para que los dos den la misma cifra sobre los mismos datos. El límite de Q necesita
    los valores propios que quedan fuera, así que el SVD se hace completo aquí.
    """
    from scipy.stats import beta as beta_dist, norm as norm_dist

    X = np.asarray(X, float)
    n = len(X)
    C = X - X.mean(axis=0)
    total_ss = float((C**2).sum())
    _U, S, _Vt = np.linalg.svd(C, full_matrices=False)
    scores = _U*S
    k = int(max(1, min(k, scores.shape[1])))
    lam = S**2/max(n - 1, 1)
    lam_k = np.where(lam[:k] > 0, lam[:k], np.inf)
    t2 = ((scores[:, :k]**2)/lam_k).sum(axis=1)
    fila_ss = (C**2).sum(axis=1)
    q = np.maximum(0.0, fila_ss - (scores[:, :k]**2).sum(axis=1))

    if n - k - 1 > 0:
        t2lim = (n - 1)**2/n*beta_dist.ppf(1 - alpha, k/2, (n - k - 1)/2)
    else:
        t2lim = np.inf
    resid = lam[k:]
    t1, t2s, t3 = resid.sum(), (resid**2).sum(), (resid**3).sum()
    if t1 <= 0 or t2s <= 0:
        qlim = np.inf
    else:
        h0 = 1 - 2*t1*t3/(3*t2s**2)
        z = norm_dist.ppf(1 - alpha)
        qlim = t1*(z*np.sqrt(2*t2s*h0*h0)/t1 + 1 + t2s*h0*(h0 - 1)/(t1*t1))**(1/h0)
    return dict(t2=t2, q=q, t2lim=float(t2lim), qlim=float(qlim), k=k)


def lof(Z, k=5):
    """Local Outlier Factor, igual que el del dashboard: distancia euclídea, sin normalizar."""
    Z = np.asarray(Z, float)
    n = len(Z)
    k = int(max(1, min(k, n - 1)))
    d = np.sqrt(np.maximum(0, ((Z[:, None, :] - Z[None, :, :])**2).sum(-1)))
    np.fill_diagonal(d, np.inf)
    vecinos = np.argsort(d, axis=1)[:, :k]
    kdist = np.array([d[i, vecinos[i, -1]] for i in range(n)])
    lrd = np.empty(n)
    for i in range(n):
        alcance = np.maximum(kdist[vecinos[i]], d[i, vecinos[i]])
        lrd[i] = 1/(alcance.mean() or 1e-300)
    return np.array([lrd[vecinos[i]].mean()/lrd[i] for i in range(n)])


def calidad_cruda(x, Y):
    """A máx en 1800–900 y ruido en 2000–2200, como el Q_Amax del dashboard."""
    x = np.asarray(x, float)
    Y = np.asarray(Y, float)
    huella = (x >= 900) & (x <= 1800)
    amax = Y[:, huella].max(axis=1) if huella.any() else np.full(len(Y), np.nan)
    banda = (x >= 2000) & (x <= 2200)
    if banda.sum() < 5:
        return amax, np.full(len(Y), np.nan)
    xs = x[banda]
    centrado = xs - xs.mean()
    sxx = float((centrado**2).sum())
    ruido = []
    for y in Y[:, banda]:
        b = float((centrado*(y - y.mean())).sum())/sxx if sxx else 0.0
        r = y - y.mean() - b*centrado
        ruido.append(float(np.sqrt((r**2).sum()/max(len(xs) - 2, 1))))
    return amax, np.array(ruido)


def _preparar_numba():
    """UMAP compila su código la primera vez: con caché en disco, eso pasa una vez por computador.

    Medido en el paquete: 156 s la primera llamada en un proceso nuevo, y enseguida la siguiente.
    Sin esta carpeta, esos dos minutos y medio vuelven cada vez que se abre la aplicación.
    """
    import os

    if os.environ.get('NUMBA_CACHE_DIR'):
        return
    base = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
    carpeta = os.path.join(base, 'FTIR', 'App', 'numba')
    try:
        os.makedirs(carpeta, exist_ok=True)
        os.environ['NUMBA_CACHE_DIR'] = carpeta
    except OSError:
        pass


def umap_listo():
    """¿Está UMAP en esta copia, y ya compilado? (para avisar antes de hacer esperar)."""
    import importlib.util
    import os

    if importlib.util.find_spec('umap') is None:
        return False, 'no está'
    _preparar_numba()
    carpeta = os.environ.get('NUMBA_CACHE_DIR') or ''
    hay_cache = os.path.isdir(carpeta) and any(os.scandir(carpeta))
    return True, ('listo' if hay_cache else 'sin compilar')


def autoescalar_columnas(X):
    """Cada variable dividida por su desviación: el «autoescalar» del PCA del dashboard.

    Iguala el peso de todas las frecuencias, también el de las que solo traen ruido, así que con
    espectros derivados suele empeorar. Está porque el dashboard lo ofrece.
    """
    X = np.asarray(X, float)
    s = X.std(axis=0)
    s[s < 1e-12] = 1.0
    return X/s


def auto_parametros(n):
    """Los valores que el dashboard calcula solo cuando una casilla «auto» está puesta."""
    return dict(k_entrada=int(max(2, min(30, n - 1))),
                perplejidad=float(max(5.0, min(30.0, (n - 1)/3))),
                iteraciones=1000,
                lr=float(max(200.0, n/12)),
                vecinos=int(max(2, min(15, n - 1))))


def _entrada(X, metodo, k_entrada, autoescalar):
    """Lo que recibe t-SNE o UMAP: los espectros, o sus primeras componentes principales."""
    X = autoescalar_columnas(X) if autoescalar else np.asarray(X, float)
    if metodo == 'pca' or not k_entrada:
        return X, ''
    k = int(min(k_entrada, len(X) - 1, X.shape[1]))
    if k < 2:
        return X, ''
    p = pca(X, k=k)
    return p.scores, (f'sobre {k} componentes principales '
                      f'({p.varianza.sum()*100:.1f} % de la varianza)'.replace('.', ','))


def proyeccion(X, metodo='pca', semilla=0, perplejidad=30, vecinos=15, dims=2, ejes=None,
               autoescalar=False, k_entrada=0, iteraciones=1000, lr=200.0, exageracion=12.0,
               inicio='pca', min_dist=0.1, metrica='euclidean', epocas=0):
    """(puntos de `dims` columnas, etiquetas de los ejes, nota). pca, tsne o umap, en 2D o en 3D.

    `ejes` elige qué componentes principales se dibujan, 0 para PC1; los demás parámetros son los de
    la sección «Método» del dashboard. Con menos espectros que dimensiones pedidas no hay tres ejes
    que calcular, así que se avisa en vez de devolver una tercera columna de ceros.
    """
    dims = 3 if int(dims) == 3 else 2
    if dims == 3 and len(X) < 4:
        raise ValueError(f'con {len(X)} espectros no hay tres dimensiones que mostrar: hacen falta 4')
    if metodo == 'pca':
        cuales = list(ejes or range(dims))[:dims]
        p = pca(X, k=max(cuales) + 1 if cuales else dims)
        if len(p.varianza) <= max(cuales):
            raise ValueError(f'estos espectros no dan {max(cuales) + 1} componentes principales')
        nota = 'variables autoescaladas' if autoescalar else ''
        if autoescalar:
            p = pca(autoescalar_columnas(X), k=max(cuales) + 1)
        return (p.scores[:, cuales],
                tuple(f'PC{j + 1} ({p.varianza[j]*100:.1f} %)'.replace('.', ',') for j in cuales),
                nota)

    Z0, nota_pc = _entrada(X, metodo, k_entrada, autoescalar)
    if metodo == 'tsne':
        from sklearn.manifold import TSNE
        perp = float(min(perplejidad, max(5, (len(Z0) - 1)/3)))
        opciones = dict(n_components=dims, perplexity=perp, init=inicio, random_state=semilla,
                        learning_rate=float(lr), early_exaggeration=float(exageracion))
        try:
            Z = TSNE(**opciones, max_iter=int(iteraciones)).fit_transform(Z0)
        except TypeError:                        # scikit-learn anterior a 1.5
            Z = TSNE(**opciones, n_iter=int(iteraciones)).fit_transform(Z0)
        return Z, tuple(f't-SNE {i + 1}' for i in range(dims)), (
            f'perplejidad {perp:.1f}'.replace('.', ',') +
            f', {int(iteraciones)} iteraciones, semilla {semilla}' +
            (f', {nota_pc}' if nota_pc else '') + '. Las distancias entre grupos no significan nada: '
            't-SNE solo conserva la vecindad.')
    if metodo == 'umap':
        try:
            _preparar_numba()
            import umap
        except ImportError:
            raise ValueError('esta copia de la aplicación no trae UMAP: ocupa 150 MB más por numba. '
                             'Usa PCA o t-SNE, o vuelve a armar el paquete con --con-umap') from None
        n = int(min(vecinos, max(2, len(Z0) - 1)))
        opciones = dict(n_components=dims, n_neighbors=n, random_state=semilla,
                        min_dist=float(min_dist), metric=metrica)
        if int(epocas) > 0:
            opciones['n_epochs'] = int(epocas)
        try:                                     # fija el trazado antiguo: si no, cambia al actualizar umap
            Z = umap.UMAP(**opciones, compatibility_layout=True).fit_transform(Z0)
        except TypeError:                        # umap-learn anterior a 0.6: ya es ese trazado
            Z = umap.UMAP(**opciones).fit_transform(Z0)
        nombre_metrica = {'euclidean': 'euclídea', 'cosine': 'coseno',
                          'correlation': 'correlación'}.get(metrica, metrica)
        return Z, tuple(f'UMAP {i + 1}' for i in range(dims)), (
            f'{n} vecinos, min_dist {min_dist:g}, métrica {nombre_metrica}, '
            f'semilla {semilla}'.replace('.', ',') +
            (f', {nota_pc}' if nota_pc else '') + '. Esta es umap-learn; el dashboard '
            'usa umap-js, que da otra disposición con los mismos datos.')
    raise ValueError(metodo)


def mezcla_prohibida(filas):
    """Avisos del proyecto: no se mezclan portaobjetos ni medios en una misma comparación."""
    avisos = []
    for campo, etiqueta in (('portaobjetos', 'portaobjetos'), ('medio', 'medio de cultivo')):
        valores = {(f.get(campo) or '').strip() for f in filas if f}
        valores.discard('')
        if len(valores) > 1:
            avisos.append(f'la selección mezcla {etiqueta}: {", ".join(sorted(valores))}')
    return avisos


def z_modificado(valores):
    """z modificado de Iglewicz–Hoaglin; si el MAD es 0 usa la desviación media, como core.js.

    Es el z robusto: con la mediana y el MAD en vez de la media y la desviación típica, un valor muy
    raro no infla la escala que debería delatarlo.
    """
    v = np.asarray(valores, float)
    if v.size == 0:
        return v
    mediana = float(np.median(v))
    desv = np.abs(v - mediana)
    mad = float(np.median(desv))
    if mad > 0:
        return 0.6745*(v - mediana)/mad
    media = float(desv.mean())
    if media > 0:
        return (v - mediana)/(1.253314*media)
    return np.zeros_like(v)


def atipicos_por_grupo(Z, X, grupos, minimo=5):
    """Cada espectro contra las réplicas de su propia condición, no contra toda la nube.

    Devuelve (z de distancia, z de correlación, grupos saltados). T², Q y LOF miran la nube entera y,
    cuando hay varias clases, marcan de más: lo que detectan es que hay más de una población. Aquí la
    comparación es dentro del grupo, que es donde un espectro mal depositado se nota de verdad.

    distancia: a la mediana del grupo en el espacio de la proyección (una mediana por componente).
    correlación: 1 − r de Pearson contra el espectro mediano del grupo (una mediana por punto).
    Los dos pasan por el z modificado dentro de su grupo. Un grupo con menos de `minimo` réplicas se
    salta entero: con tres o cuatro valores, la mediana y el MAD dicen cualquier cosa.
    """
    Z = np.asarray(Z, float)
    X = np.asarray(X, float)
    n = len(Z)
    zdist = np.full(n, np.nan)
    zcorr = np.full(n, np.nan)
    saltados = 0
    indices = {}
    for i, g in enumerate(grupos):
        indices.setdefault(g, []).append(i)
    for miembros in indices.values():
        if len(miembros) < max(2, int(minimo)):
            saltados += 1
            continue
        idx = np.array(miembros)
        centro = np.median(Z[idx], axis=0)
        dist = np.sqrt(((Z[idx] - centro)**2).sum(axis=1))
        patron = np.median(X[idx], axis=0)
        a = X[idx] - X[idx].mean(axis=1, keepdims=True)
        b = patron - patron.mean()
        denom = np.sqrt((a**2).sum(axis=1)*(b**2).sum())
        r = np.divide((a*b).sum(axis=1), denom, out=np.zeros(len(idx)), where=denom > 0)
        zdist[idx] = z_modificado(dist)
        zcorr[idx] = z_modificado(1 - r)
    return zdist, zcorr, saltados
