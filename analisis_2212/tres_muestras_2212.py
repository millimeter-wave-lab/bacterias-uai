"""Plumas, Eviscerada y Fría entre sí, SIN corrección del blanco (pedido del 28-12-2026, segunda parte).

Uso, desde la raíz de bacterias-uai:  .venv/Scripts/python analisis_2212/tres_muestras_2212.py

FIJADO ANTES DE CALCULAR
- Dos comparaciones: las tres sin filtrar y las tres filtradas (la filtrada es la misma muestra pasada por una
  membrana que debería haberla dejado sin partículas; usuario, 28-12-2026). No se junta filtrada con sin filtrar.
- Mismo método que clusters_2212.py: cadena D, separación = menor distancia entre nubes / mayor distancia interna,
  robustez en las 126 cadenas, EVISCERADA 1 fuera y repetido con ella. Sin p: un depósito por condición.
- Bandas: las ventanas de comparar_2212.py, en absorbancia. «No se tocan» = los rangos de las mediciones no se cruzan.
- Pregunta añadida por la aclaración de la membrana: ¿la nube filtrada es más compacta? (mayor distancia interna).
OJO: varias de estas cifras ya se habían visto en RESUMEN.md y CLUSTERS.md; esto las ordena, no es una prueba nueva.
"""
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()): from clusters_2212 import *   # recalcula y reescribe lo mismo (h a m)
from ftir_chain import normalize

SUF = {'sin filtrar': '', 'filtradas': ' FILTRADO'}; g3, p3 = [], []
for k, suf in SUF.items():
    for ev, extra in (('sin EVISCERADA 1', ~anom), ('con EVISCERADA 1', anom | True)):
        gs = [m + suf for m in M]; s = np.isin(cond, gs) & extra; c = cond[s]; Z = cadD(Y[s])[1]
        D_ = cdist(Z, Z); np.fill_diagonal(D_, np.inf); ve = pca(Z)[1]; cl = fcluster(linkage(Z, 'ward'), 3, 'maxclust')
        g3.append(dict(comparacion=k, espectros=ev, n=len(c), PC1=ve[0], PC2=ve[1], vecino_misma_muestra=f'{(c[D_.argmin(1)] == c).sum()}/{len(c)}', silueta=silhouette_samples(Z, c).mean(),
                       ARI_ward_3=adjusted_rand_score(c, cl), ward=' | '.join(f'{ROT[base(g)]} ' + ' '.join(map(str, cl[c == g])) for g in gs)))
        for a, b in itertools.combinations(gs, 2):
            rr = rb[(rb.caso == 'sin corrección') & (rb.A == a) & (rb.B == b)].pct_separan
            p3.append(dict(comparacion=k, espectros=ev, A=ROT[base(a)], B=ROT[base(b)], separacion=razon(Z, c == a, c == b), dist_centroides=np.linalg.norm(Z[c == a].mean(0) - Z[c == b].mean(0)),
                           pct_cadenas=rr.item() if ev.startswith('sin') else np.nan))
g3, p3 = pd.DataFrame(g3), pd.DataFrame(p3)
g3.round(3).to_csv(T / 'n_tres_muestras_global.csv', index=False, encoding='utf-8-sig'); p3.round(3).to_csv(T / 'n_tres_muestras_pares.csv', index=False, encoding='utf-8-sig')

# compacidad de cada nube, con todas las cadenas como control
Z = cadD(Y)[1]; dm = lambda Z, g: cdist(Z[g], Z[g]).max(); co = []; TT = e2.transforms_for(x, Y)
grid = [e2.feature_matrix(x, TT, w, t, n).astype(float) for w, t, n in itertools.product(WINDOWS, TRS, NMS)]
for m in M:
    a, b = (cond == m) & ~anom, cond == f'{m} FILTRADO'
    co.append(dict(muestra=ROT[m], n_sin=a.sum(), dentro_sin_filtrar=dm(Z, a), dentro_filtrada=dm(Z, b), pct_cadenas_filtrada_mas_compacta=100 * np.mean([dm(G, b) < dm(G, a) for G in grid])))
co = pd.DataFrame(co); co.round(2).to_csv(T / 'o_compacidad.csv', index=False, encoding='utf-8-sig')

# bandas
W = {'3300': (3200, 3400), '1640': (1620, 1680), '1581': (1570, 1595), '1402': (1390, 1415), '1080': (1040, 1115)}
l0 = Y[:, (x >= 1750) & (x <= 1800)].min(1); H = pd.DataFrame({n: Y[:, (x >= a) & (x <= b)].max(1) - l0 for n, (a, b) in W.items()}); fb3 = []
for k, suf in SUF.items():
    for a, b in itertools.combinations(M, 2):
        p, q = H[(cond == a + suf) & ~anom], H[(cond == b + suf) & ~anom]
        for n in W: fb3.append(dict(comparacion=k, A=ROT[a], B=ROT[b], banda=n, mediana_A=p[n].median(), mediana_B=q[n].median(), cambio_pct=100 * (q[n].median() / p[n].median() - 1), no_se_tocan=bool(p[n].max() < q[n].min() or q[n].max() < p[n].min())))
fb3 = pd.DataFrame(fb3); fb3.round(3).to_csv(T / 'p_tres_muestras_bandas.csv', index=False, encoding='utf-8-sig')

# ---------- figuras ----------
fig, axs = plt.subplots(1, 2, figsize=(13, 6), layout='constrained')
for ax, (k, suf) in zip(axs, SUF.items()):
    gs = [m + suf for m in M]; s = np.isin(cond, gs) & ~anom; c = cond[s]; P, ve, _ = pca(cadD(Y[s])[1])
    for g in gs: nube(ax, P, c, g, num[s][c == g])
    ejes(ax, ve, f'Las tres muestras, {k}'); ax.legend(fontsize=9)
lim = max(np.ptp(a.dataLim.get_points(), axis=0).max() for a in axs) * .62   # misma escala en los dos paneles
for ax in axs: q = ax.dataLim.get_points().mean(0); ax.set_aspect('equal', 'box'); ax.set(xlim=(q[0] - lim, q[0] + lim), ylim=(q[1] - lim, q[1] + lim))
fig.suptitle('22-12-2026, MirrIR, sin corrección del blanco. PCA, cadena D. Misma escala en los dos gráficos\nCada nube es un depósito; el número es el orden de medición')
fig.savefig(F / '9_tres_muestras_clusters.png'); plt.close(fig)

S = normalize(Y[:, v], x[v], 'snv'); fig, axs = plt.subplots(1, 2, figsize=(14, 5.2), sharey=True, layout='constrained')
for ax, (k, suf) in zip(axs, SUF.items()):
    for m in M:
        A = S[(cond == m + suf) & ~anom]; ax.fill_between(x[v], A.min(0), A.max(0), color=COL[m], alpha=.2, lw=0); ax.plot(x[v], A.mean(0), color=COL[m], lw=1.7, label=ROT[m])
    for b in (1640, 1581, 1402, 1080): ax.axvline(b, color='#999', lw=.8, ls=':'); ax.text(b, 1.0, f' {b}', transform=ax.get_xaxis_transform(), fontsize=8.5, color='#555', va='top')
    ax.set(xlim=(1800, 900), title=f'Las tres muestras, {k}', xlabel='Número de onda (cm$^{-1}$)'); ax.legend(loc='upper center', bbox_to_anchor=(.57, .93))
axs[0].set_ylabel('Absorbancia normalizada (SNV)'); fig.suptitle('Forma de los espectros: promedio y rango de las mediciones de cada depósito')
fig.savefig(F / '10_tres_muestras_espectros.png'); plt.close(fig)

fig, axs = plt.subplots(1, 5, figsize=(14, 4.4), layout='constrained')
for ax, n in zip(axs, W):
    for i, m in enumerate(M):
        for dx, suf in ((-.16, ''), (.16, ' FILTRADO')):
            h = H[n][(cond == m + suf) & ~anom]; f = bool(suf); ax.plot([i + dx - .1, i + dx + .1], [h.median()] * 2, color=COL[m], lw=2)
            ax.scatter([i + dx] * len(h), h, s=46, marker='^' if f else 'o', facecolor='white' if f else COL[m], edgecolor=COL[m], lw=1.5, zorder=3)
    ax.set_xticks(range(3), [ROT[m] for m in M]); ax.set(title=f'{n} cm$^{{-1}}$', xlim=(-.5, 2.5)); ax.set_ylim(0, H[n][(cond != BL) & ~anom].max() * 1.08)
axs[0].set_ylabel('Altura de la banda (absorbancia)')
fig.suptitle('Altura de cada banda. Círculo lleno: sin filtrar. Triángulo vacío: filtrada. Raya: mediana'); fig.savefig(F / '11_tres_muestras_bandas.png'); plt.close(fig)

for t in (g3, p3, co): print(t.round(2).to_string(index=False), '\n')
print(fb3.assign(t=fb3.cambio_pct.round(0).astype(int).astype(str) + np.where(fb3.no_se_tocan, '*', '')).pivot_table(index=['comparacion', 'A', 'B'], columns='banda', values='t', aggfunc='first', sort=False).to_string())
print(H.assign(c=cond)[~anom].groupby('c', sort=False).agg(lambda s: ' '.join(f'{z:.3f}' for z in s)).to_string())
f3 = fr[(fr.caso == 'sin corrección') & ~((fr.A == BL) | (fr.B == BL)) & np.array([('FILTRADO' in a) == ('FILTRADO' in b) for a, b in zip(fr.A, fr.B)])]
pv = f3.groupby(['A', 'B', 'ventana'], sort=False).sep.mean().mul(100).unstack().join(f3.groupby(['A', 'B', 'norma'], sort=False).sep.mean().mul(100).unstack()); pv.round(0).to_csv(T / 'q_tres_muestras_por_ventana.csv', encoding='utf-8-sig'); print(pv.round(0).to_string())
