"""Clusters del 22-12-2026 (lavados de pollo, MirrIR), con y sin corrección del blanco BPW. Pedido del 28-12-2026.

Uso, desde la raíz de bacterias-uai:  .venv/Scripts/python analisis_2212/clusters_2212.py

FIJADO ANTES DE CALCULAR
- Cadena D del proyecto (SG 11,3 2ª derivada -> SNV, 1900-900). Es la de las figuras principales.
- Corrección del blanco: a cada espectro crudo se le resta la media de los 2 blancos BPW, factor 1, antes de la
  derivada (igual que `blank_mean_for` del repositorio). Sin corrección: 7 nubes (6 + blanco). Con corrección: 6.
- EVISCERADA 1 fuera de las figuras principales (espectro casi idéntico al de vidrio); se repite todo con ella.
- Nube separada de otra: la menor distancia entre ellas supera la mayor distancia interna de ambas.
- Robustez: se repite en la rejilla del repositorio (7 ventanas x 6 transformaciones x 3 normalizaciones = 126) y se
  informa el PORCENTAJE de cadenas que separan, nunca la mejor.
- AÑADIDO DESPUÉS de ver el dendrograma: el coseno entre los cambios que produce el filtrado en cada muestra (m_...csv).
- Sin p: hay un depósito por condición. Las 3 mediciones son repeticiones del mismo depósito.
"""
import itertools, pathlib, sys
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np, openpyxl, pandas as pd
from scipy.cluster.hierarchy import dendrogram, fcluster, linkage
from scipy.spatial import ConvexHull
from scipy.spatial.distance import cdist
from sklearn.metrics import adjusted_rand_score, silhouette_samples
AQUI = pathlib.Path(__file__).resolve().parent; RAIZ = AQUI.parent
sys.path[:0] = [str(RAIZ / p) for p in ('.claude/skills/ftir-datos/scripts', 'microorganismos-uai/analisis_cadenas_por_escenario', 'microorganismos-uai/analisis_escenarios_por_dia')]
from construir_cache import leer_hoja
from ftir_chain import preprocess_blocks
from ftir_sweep import blocks_for
import esc_motor2 as e2
from esc_motor import WINDOWS

T, F = AQUI / 'tablas', AQUI / 'figuras'
wb = openpyxl.load_workbook(RAIZ / 'ftir_jasco/data/2212.xlsx', read_only=True, data_only=True)
esp = {ws.title: r for ws in wb.worksheets if (r := leer_hoja(ws)) is not None}; wb.close()
hojas = np.array(list(esp)); x = esp[hojas[0]][0]; Y = np.vstack([esp[h][1] for h in hojas])
cond = np.array([h.rsplit(' ', 1)[0].strip() for h in hojas]); BL = 'BLANCO BPW'; anom = hojas == 'EVISCERADA 1'
assert len(hojas) == 20 and (cond == BL).sum() == 2
B = Y[cond == BL].mean(0)
CASOS = {'sin corrección': (Y, np.ones(20, bool)), 'con corrección': (Y - B, cond != BL)}
M = ['PLUMAS', 'EVISCERADA', 'FRIA']; ORDEN = [c for m in M for c in (m, f'{m} FILTRADO')] + [BL]
ROT = {'PLUMAS': 'Plumas', 'EVISCERADA': 'Eviscerada', 'FRIA': 'Fría', BL: 'Blanco BPW'}
COL = {'PLUMAS': '#0072B2', 'EVISCERADA': '#D55E00', 'FRIA': '#009E73', BL: '#666666'}
base = lambda c: c.replace(' FILTRADO', ''); rot = lambda c: ROT[base(c)] + (' filtrada' if 'FILTRADO' in c else '' if c == BL else ' sin filtrar')
CD = blocks_for(dict(sg=(11, 3, 2), base=None, norm='snv'), '1900-900')
cadD = lambda A: preprocess_blocks(x, A, CD)
xD = cadD(Y)[0]

def pca(Z):
    U, s, _V = np.linalg.svd(Z - Z.mean(0), full_matrices=False); return U * s, 100 * s**2 / (s**2).sum(), _V
def razon(Z, a, b):
    """(menor distancia entre a y b) / (mayor distancia dentro de a o de b); > 1 = nubes separadas."""
    den = max(cdist(Z[g], Z[g]).max() for g in (a, b)); return cdist(Z[a], Z[b]).min() / den if den else np.nan

# ---------- 1. global: métricas ----------
fg, fc, fp = [], [], []
for caso, (A, quien) in CASOS.items():
    for ev, sel in (('sin EVISCERADA 1', quien & ~anom), ('con EVISCERADA 1', quien)):
        Z = cadD(A[sel])[1]; c = cond[sel]; gs = [g for g in ORDEN if g in c]; k = len(gs)
        D_ = cdist(Z, Z); np.fill_diagonal(D_, np.inf); vec = c[D_.argmin(1)]
        sil = silhouette_samples(Z, c); L = linkage(Z, 'ward'); cl = fcluster(L, k, 'maxclust'); ve = pca(Z)[1]
        gn = np.array([base(z) for z in c]); azar = np.mean([(np.sum(c == z) - 1) / (len(c) - 1) for z in c])
        fg.append(dict(caso=caso, espectros=ev, nubes=k, n=len(c), PC1=ve[0], PC2=ve[1], silueta_media=sil.mean(), vecino_misma_condicion=f'{(vec == c).sum()}/{len(c)}',
                       esperado_azar_pct=100 * azar, vecino_misma_muestra=f'{sum(base(a) == b for a, b in zip(vec, gn))}/{len(c)}', ARI_ward=adjusted_rand_score(c, cl)))
        for g in gs:
            otras = {h: razon(Z, c == g, c == h) for h in gs if h != g}; peor = min(otras, key=otras.get)
            fc.append(dict(caso=caso, espectros=ev, nube=g, n=(c == g).sum(), silueta=sil[c == g].mean(), separada_de=f'{sum(v > 1 for v in otras.values())}/{k-1}', menos_separada_de=peor, razon_menor=otras[peor],
                           clusters_ward=' '.join(map(str, cl[c == g]))))
        for a, b in itertools.combinations(gs, 2): fp.append(dict(caso=caso, espectros=ev, A=a, B=b, razon=razon(Z, c == a, c == b)))
fg, fc, fp = map(pd.DataFrame, (fg, fc, fp))
fg.round(3).to_csv(T / 'h_clusters_global.csv', index=False, encoding='utf-8-sig'); fc.round(3).to_csv(T / 'i_clusters_por_nube.csv', index=False, encoding='utf-8-sig')
fp.round(3).to_csv(T / 'j_clusters_pares.csv', index=False, encoding='utf-8-sig')

# ---------- 2. robustez en la rejilla ----------
TRS, NMS = ['raw', 'sg0', 'd1', 'd2_11', 'd2_21', 'lin'], ['none', 'snv', 'l2']; fr = []
PARES = [(a, b) for a, b in itertools.combinations(ORDEN, 2)]
for caso, (A, quien) in CASOS.items():
    sel = quien & ~anom; c = cond[sel]; TT = e2.transforms_for(x, A[sel])
    for w, t, nm in itertools.product(WINDOWS, TRS, NMS):
        Z = e2.feature_matrix(x, TT, w, t, nm).astype(float)
        for a, b in PARES:
            if a in c and b in c: fr.append(dict(caso=caso, ventana=w, transf=t, norma=nm, A=a, B=b, razon=razon(Z, c == a, c == b)))
fr = pd.DataFrame(fr); fr['sep'] = fr.razon > 1
rb = fr.groupby(['caso', 'A', 'B'], sort=False).agg(cadenas=('sep', 'size'), pct_separan=('sep', lambda s: 100 * s.mean()), razon_mediana=('razon', 'median')).reset_index()
rb.round(2).to_csv(T / 'k_robustez_pares.csv', index=False, encoding='utf-8-sig')
FP = rb[[base(a) == base(b) for a, b in zip(rb.A, rb.B)]]
porn = fr[[base(a) == base(b) for a, b in zip(fr.A, fr.B)]].groupby(['caso', 'A', 'norma']).sep.mean().mul(100).unstack()
porv = fr[[base(a) == base(b) for a, b in zip(fr.A, fr.B)]].groupby(['caso', 'A', 'ventana']).sep.mean().mul(100).unstack()
porv.join(porn).round(0).to_csv(T / 'k_robustez_filtrado_por_ventana.csv', encoding='utf-8-sig')

# ---------- 3. qué bandas mueven cada par (PC1 del par, cadena D) ----------
WB = {'1700-1600': (1600, 1700), '1600-1500': (1500, 1600), '1500-1430': (1430, 1500), '1430-1370': (1370, 1430), '1370-1200': (1200, 1370), '1200-1000': (1000, 1200), '1000-900': (900, 1000)}
fb = []
for caso, (A, quien) in CASOS.items():
    for m in M:
        s = np.where(np.isin(cond, [m, f'{m} FILTRADO']) & ~anom)[0]; Z = cadD(A[s])[1]; P, ve, V = pca(Z); d = Z[cond[s] != m].mean(0) - Z[cond[s] == m].mean(0)
        fb.append(dict(caso=caso, muestra=m, PC1=ve[0], razon=razon(Z, cond[s] == m, cond[s] != m), **{k: 100 * (d[(xD >= lo) & (xD < hi)]**2).sum() / (d**2).sum() for k, (lo, hi) in WB.items()}))
fb = pd.DataFrame(fb); fb.round(2).to_csv(T / 'l_filtrado_que_cambia.csv', index=False, encoding='utf-8-sig')

# ---------- 4. ¿el filtrado mueve a las tres muestras en la misma dirección? (añadido después de ver el dendrograma) ----------
fm = []
for caso, (A, quien) in CASOS.items():
    sel = quien & ~anom; Z = cadD(A[sel])[1]; c = cond[sel]; d = {m: Z[c == f'{m} FILTRADO'].mean(0) - Z[c == m].mean(0) for m in M}
    for a, b in itertools.combinations(M, 2): fm.append(dict(caso=caso, A=a, B=b, coseno=d[a] @ d[b] / np.linalg.norm(d[a]) / np.linalg.norm(d[b])))
    for e in ('', ' FILTRADO'):
        for a, b in itertools.combinations(M, 2): fm.append(dict(caso=caso, A=a + e, B=b + e, distancia_centroides=np.linalg.norm(Z[c == a + e].mean(0) - Z[c == b + e].mean(0))))
    for m in M: fm.append(dict(caso=caso, A=m, B=f'{m} FILTRADO', distancia_centroides=np.linalg.norm(d[m])))
fm = pd.DataFrame(fm); fm.round(3).to_csv(T / 'm_direccion_del_filtrado.csv', index=False, encoding='utf-8-sig')

# ---------- figuras ----------
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False, 'savefig.dpi': 150, 'axes.grid': True, 'grid.color': '#ececec', 'axes.axisbelow': True})
def nube(ax, P, c, g, num=None):
    p = P[c == g][:, :2]; col = COL[base(g)]; f = 'FILTRADO' in g
    if len(p) > 2: h = p[ConvexHull(p).vertices]; ax.fill(*h.T, color=col, alpha=.10 if f else .22, lw=0); ax.plot(*np.vstack([h, h[:1]]).T, color=col, lw=1.1, ls='--' if f else '-')
    else: ax.plot(*p.T, color=col, lw=1.1)
    ax.scatter(*p.T, s=62, marker='s' if g == BL else '^' if f else 'o', facecolor='white' if f else col, edgecolor=col, lw=1.6, zorder=3, label=rot(g))
    if num is not None:
        for q, n in zip(p, num): ax.annotate(n, q, xytext=(7, 5), textcoords='offset points', fontsize=8.5, color='#444')
def ejes(ax, ve, tit): ax.set(xlabel=f'PC1 ({ve[0]:.0f} %)', ylabel=f'PC2 ({ve[1]:.0f} %)', title=tit); ax.margins(.13); ax.set_aspect('equal', 'datalim')
num = np.array([h[-1] for h in hojas])

for ev, extra, fn in (('sin EVISCERADA 1', ~anom, '5_clusters_global.png'), ('con EVISCERADA 1', anom | True, '5b_clusters_global_con_eviscerada1.png')):
    fig, axs = plt.subplots(1, 2, figsize=(13.5, 6.6), layout='constrained')
    for ax, (caso, (A, quien)) in zip(axs, CASOS.items()):
        sel = quien & extra; c = cond[sel]; P, ve, _ = pca(cadD(A[sel])[1]); gs = [g for g in ORDEN if g in c]
        for g in gs: nube(ax, P, c, g)
        ejes(ax, ve, f'{caso.capitalize()} del blanco BPW: {len(gs)} nubes')
    h, l = axs[0].get_legend_handles_labels(); fig.legend(h, l, loc='outside lower center', ncols=4, frameon=False)
    fig.suptitle(f'22-12-2026, MirrIR: clusters por muestra y filtrado ({ev}). PCA, cadena D\nCada nube es UN depósito medido 2 o 3 veces')
    fig.savefig(F / fn); plt.close(fig)

for ev, extra, fn in (('sin EVISCERADA 1', ~anom, '6_clusters_filtrado_por_muestra.png'), ('con EVISCERADA 1', anom | True, '6b_clusters_filtrado_con_eviscerada1.png')):
    fig, axs = plt.subplots(2, 3, figsize=(14, 9), layout='constrained')
    for fila, (caso, (A, _)) in zip(axs, CASOS.items()):
        for ax, m in zip(fila, M):
            s = np.isin(cond, [m, f'{m} FILTRADO']) & extra; Z = cadD(A[s])[1]; P, ve, _v = pca(Z); c = cond[s]
            for g in (m, f'{m} FILTRADO'): nube(ax, P, c, g, num[s][c == g])
            r = razon(Z, c == m, c != m); ejes(ax, ve, f'{ROT[m]}, {caso}\nseparación {r:.2f}: ' + ('nubes separadas' if r > 1 else 'nubes no separadas')); ax.legend(fontsize=8.5)
    fig.suptitle(f'Filtrada contra sin filtrar, muestra por muestra ({ev}). PCA, cadena D. El número es el orden de medición\nSeparación = menor distancia entre nubes / mayor distancia dentro de una nube (más de 1: separadas)')
    fig.savefig(F / fn); plt.close(fig)

fig, axs = plt.subplots(1, 3, figsize=(14, 4.8), sharey=True, layout='constrained'); v = (x >= 900) & (x <= 1800)
Yb = Y - Y[:, (x >= 1750) & (x <= 1800)].min(1)[:, None]
for ax, m in zip(axs, M):
    a, b = Yb[(cond == m) & ~anom][:, v], Yb[cond == f'{m} FILTRADO'][:, v]; d = (b[:, None] - a[None]).reshape(-1, v.sum())
    ax.axhline(0, color='#888', lw=.8); ax.fill_between(x[v], d.min(0), d.max(0), color=COL[m], alpha=.22, lw=0, label='rango de todos los pares'); ax.plot(x[v], b.mean(0) - a.mean(0), color=COL[m], lw=1.6, label='diferencia media')
    ax.set(xlim=(1800, 900), title=ROT[m], xlabel='Número de onda (cm$^{-1}$)'); ax.legend(fontsize=8.5, loc='lower left')
axs[0].set_ylabel('Absorbancia filtrada − sin filtrar')
fig.suptitle('Qué cambia al filtrar (sin EVISCERADA 1). Esta resta es idéntica con y sin corrección del blanco'); fig.savefig(F / '7_que_cambia_al_filtrar.png'); plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(14, 6.4), layout='constrained')
for ax, (caso, (A, quien)) in zip(axs, CASOS.items()):
    sel = quien & ~anom; et = [f'{rot(c)} {n}' for c, n in zip(cond[sel], num[sel])]
    dendrogram(linkage(cadD(A[sel])[1], 'ward'), labels=et, orientation='left', ax=ax, color_threshold=0, above_threshold_color='#555', leaf_font_size=9)
    for t in ax.get_yticklabels(): t.set_color(next(COL[k] for k in COL if t.get_text().startswith(ROT[k])))
    ax.set(title=f'{caso.capitalize()} del blanco', xlabel='Distancia de unión (Ward)'); ax.grid(False)
fig.suptitle('Agrupamiento jerárquico sin etiquetas, cadena D (sin EVISCERADA 1)'); fig.savefig(F / '8_dendrograma.png'); plt.close(fig)

pd.set_option('display.width', 260); pd.set_option('display.max_columns', 40); pd.set_option('display.max_rows', 200)
print(fg.round(3).to_string(index=False)); print(fc.round(2).to_string(index=False)); print(FP.round(2).to_string(index=False)); print(porv.join(porn).round(0).to_string()); print(fb.round(2).to_string(index=False))
print(rb.pivot_table(index=['A', 'B'], columns='caso', values=['pct_separan', 'razon_mediana'], sort=False).round(2).to_string())
# comprobaciones pedidas por la revisión: EVISCERADA FILTRADO 3 y silueta sin contar el blanco
s = ~anom; Z = cadD(Y[s])[1]; h = list(hojas[s]); c = cond[s]; z = lambda n: Z[h.index(n)]; ef = [z(f'EVISCERADA FILTRADO {i}') for i in (1, 2, 3)]
dF = Z[c == 'FRIA FILTRADO'].mean(0) - Z[c == 'FRIA'].mean(0); dE = (ef[0] + ef[1]) / 2 - ef[2]
print('EF3 a las sin filtrar', [round(np.linalg.norm(ef[2] - z(f'EVISCERADA {i}')), 1) for i in (2, 3)], 'a EF1 y EF2', [round(np.linalg.norm(ef[2] - e), 1) for e in ef[:2]],
      '| coseno (EF1-2 menos EF3) con el cambio de Fría', round(dE @ dF / np.linalg.norm(dE) / np.linalg.norm(dF), 2), '| silueta sin blanco', round(silhouette_samples(Z[c != BL], c[c != BL]).mean(), 2))
print(fm.round(2).to_string(index=False))
q = (x > 1500) & (x < 1700); print('mínimo de (muestra - blanco) en 1700-1500, por condición:', {g: round((Y - B)[(cond == g) & ~anom][:, q].min(1).mean(), 3) for g in ORDEN})
