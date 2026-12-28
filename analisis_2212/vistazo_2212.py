"""Vistazo descriptivo de ftir_jasco/data/2212.xlsx (lavados de pollo, 22-12-2026, MirrIR).

Uso, desde la raíz de bacterias-uai:  .venv/Scripts/python analisis_2212/vistazo_2212.py
Solo lee la planilla y su inventario. Sin p, barridos ni clasificadores: hay UNA preparación por condición.
Fijado de antemano: SNV en 1800–900 para el parecido, cadena D para la PCA, y todo con y sin EVISCERADA 1.
Añadido DESPUÉS de ver los espectros: la ventana 1570–1595 (altura_1581) y la posición del máximo en 1500–1700.
"""
import itertools, pathlib, sys
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, matplotlib.dates as mdates
import numpy as np, openpyxl, pandas as pd

AQUI = pathlib.Path(__file__).resolve().parent; RAIZ = AQUI.parent
sys.path[:0] = [str(RAIZ / '.claude/skills/ftir-datos/scripts'), str(RAIZ / 'microorganismos-uai/analisis_cadenas_por_escenario')]
from construir_cache import leer_hoja
from ftir_chain import normalize, preprocess_blocks
from ftir_sweep import blocks_for

T, F = AQUI / 'tablas', AQUI / 'figuras'; T.mkdir(exist_ok=True); F.mkdir(exist_ok=True)
ANOM = 'EVISCERADA 1'
COL = {'PLUMAS': '#0072B2', 'EVISCERADA': '#D55E00', 'FRIA': '#009E73', 'BLANCO BPW': '#777777'}
ROT = {'PLUMAS': 'PLUMAS', 'EVISCERADA': 'EVISCERADA', 'FRIA': 'FRÍA', 'BLANCO BPW': 'BLANCO BPW'}

# ---------- datos ----------
inv = pd.read_csv(RAIZ / 'microorganismos-uai/inventario_datos/inventario_espectros_2212.csv', dtype={'archivo': str})
wb = openpyxl.load_workbook(RAIZ / 'ftir_jasco/data/2212.xlsx', read_only=True, data_only=True)
esp = {ws.title: r for ws in wb.worksheets if (r := leer_hoja(ws)) is not None}; wb.close()
assert set(esp) == set(inv.hoja) and len(inv) == 20
x = esp[inv.hoja[0]][0]; Y = np.vstack([esp[h][1] for h in inv.hoja])
w = lambda a, b: (x >= a) & (x <= b)
inv['base'] = inv.hoja.str.replace(r'( FILTRADO)? \d$', '', regex=True)
inv['filt'] = inv.hoja.str.contains('FILTRADO')
inv['cond'] = inv.base + np.where(inv.filt, ' FILTRADO', '')
inv['hora'] = pd.to_datetime('2026-12-22 ' + inv.hora_medicion)
ORDEN = ['PLUMAS', 'PLUMAS FILTRADO', 'EVISCERADA', 'EVISCERADA FILTRADO', 'FRIA', 'FRIA FILTRADO', 'BLANCO BPW']

# métricas con las definiciones del inventario, comprobadas contra él
l0 = Y[:, w(1750, 1800)].min(1)
for c, (a, b) in {'altura_1640': (1620, 1680), 'altura_1540': (1520, 1565), 'altura_1080': (1040, 1115),
                  'altura_2920': (2900, 2940), 'altura_3300': (3200, 3400)}.items():
    assert np.abs(Y[:, w(a, b)].max(1) - l0 - inv[c]).max() < 1e-4, c
assert np.abs(Y[:, w(900, 1800)].max(1) - inv.A_max_1800_900).max() < 1e-4
inv['altura_1581'] = Y[:, w(1570, 1595)].max(1) - l0
pos = lambda a, b: x[w(a, b)][Y[:, w(a, b)].argmax(1)]
inv['pos_max_1800_900'], inv['pos_max_1500_1700'] = pos(900, 1800), pos(1500, 1700)
sin = inv.hoja != ANOM

# ---------- tablas ----------
inv.groupby('cond').agg(n_espectros=('hoja', 'size'), n_preparaciones=('base', lambda s: 'no consta (1 o 2)' if s.iloc[0] == 'BLANCO BPW' else '1'), hora_inicio=('hora_medicion', 'min'),
    hora_fin=('hora_medicion', 'max')).loc[ORDEN].to_csv(T / 'a_contenido.csv', encoding='utf-8-sig')

inv[['hoja', 'cond', 'hora_medicion', 'A_max_1800_900', 'pos_max_1800_900', 'pos_max_1500_1700', 'altura_1640', 'altura_1581',
     'altura_1540', 'altura_1080', 'altura_2920', 'altura_3300', 'CO2_2300_2400']].sort_values('hora_medicion').round(4).to_csv(
    T / 'por_espectro.csv', index=False, encoding='utf-8-sig')

MET = ['A_max_1800_900', 'altura_1640', 'altura_1581', 'altura_1540', 'altura_1080', 'altura_2920', 'altura_3300']
def grupos():
    for c in ORDEN: yield c, inv[inv.cond == c]
    yield f'EVISCERADA (sin {ANOM})', inv[(inv.cond == 'EVISCERADA') & sin]
b = pd.DataFrame([dict(condicion=c, medida=m, n=len(g), mediana=g[m].median(), minimo=g[m].min(), maximo=g[m].max(),
                       CV_pct=100 * g[m].std(ddof=1) / g[m].mean()) for c, g in grupos() for m in MET])
b.round(4).to_csv(T / 'b_bandas_por_condicion.csv', index=False, encoding='utf-8-sig')

med = b.pivot(index='condicion', columns='medida', values='mediana')[MET]
c = pd.DataFrame({f'{m} filtrado / {s}': med.loc[f'{m} FILTRADO'] / med.loc[s] for m, s in
                  [('PLUMAS', 'PLUMAS'), ('EVISCERADA', 'EVISCERADA'), ('EVISCERADA', f'EVISCERADA (sin {ANOM})'), ('FRIA', 'FRIA')]}).T
c.round(3).to_csv(T / 'c_razon_filtrado.csv', index_label='comparacion', encoding='utf-8-sig')

S = normalize(Y[:, w(900, 1800)], x[w(900, 1800)], 'snv'); R = np.corrcoef(S)
def par(c1, c2, usar):
    i, j = np.where((inv.cond == c1) & usar)[0], np.where((inv.cond == c2) & usar)[0]
    return [R[p, q] for p, q in (itertools.combinations(i, 2) if c1 == c2 else itertools.product(i, j))]
for nombre, usar in (('con', sin | True), ('sin', sin)):
    M = pd.DataFrame([[np.median(par(p, q, usar)) for q in ORDEN] for p in ORDEN], ORDEN, ORDEN)
    M.round(3).to_csv(T / f'd_correlacion_{nombre}_eviscerada1.csv', index_label='mediana de r', encoding='utf-8-sig')
filas = []
for nombre, usar in (('con', sin | True), ('sin', sin)):
    for p in ORDEN[:-1]:
        dentro, bl = par(p, p, usar), par(p, 'BLANCO BPW', usar)
        otras = {q: np.median(par(p, q, usar)) for q in ORDEN[:-1] if q != p}; cerca = max(otras, key=otras.get)
        filas.append(dict(EVISCERADA_1=nombre, condicion=p, r_dentro_mediana=np.median(dentro), r_dentro_min=min(dentro), n_pares_dentro=len(dentro),
                          mas_parecida=cerca, r_mas_parecida=otras[cerca], r_otras_min=min(otras.values()), r_blancos_mediana=np.median(bl)))
d = pd.DataFrame(filas); d.round(3).to_csv(T / 'd_parecido_resumen.csv', index=False, encoding='utf-8-sig')

# anomalía: máximo y ancho a media altura de EVISCERADA 1, y qué valen EVISCERADA 2 y 3 en los mismos puntos
y1 = Y[~sin][0]; k = np.where(w(850, 1800))[0][y1[w(850, 1800)].argmax()]; lo = hi = k
while y1[lo] > y1[k] / 2: lo -= 1
while y1[hi] > y1[k] / 2: hi += 1
pd.DataFrame([dict(hoja=h, pos_max_EV1=x[k], semialtura_desde=x[lo] if h == ANOM else np.nan, semialtura_hasta=x[hi] if h == ANOM else np.nan,
                   **{f'A_{n}': Y[i, np.abs(x - n).argmin()] for n in (762, 902, 1402, 1541, 1581, 1651, 1745)})
              for i, h in enumerate(inv.hoja) if h in (ANOM, 'EVISCERADA 2', 'EVISCERADA 3')]).round(3).to_csv(T / 'anomalia_eviscerada1.csv', index=False, encoding='utf-8-sig')

# ---------- figuras ----------
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False, 'savefig.dpi': 150, 'axes.grid': True,
                     'grid.color': '#e6e6e6', 'axes.axisbelow': True})
v = w(900, 1800)
fig, axs = plt.subplots(2, 2, figsize=(12, 8.4), layout='constrained')
for ax, (m, rec) in zip(axs.flat, [('PLUMAS', 0), ('EVISCERADA', 0), ('FRIA', 0), ('EVISCERADA', 1)]):
    for i in np.where(inv.base == 'BLANCO BPW')[0]: ax.plot(x[v], Y[i, v], color='#aaaaaa', lw=1.2, label='Blanco BPW')
    for i in np.where(inv.base == m)[0]:
        an = inv.hoja[i] == ANOM
        ax.plot(x[v], Y[i, v], color='black' if an else COL[m], lw=1.3, ls=':' if an else '--' if inv.filt[i] else '-',
                label=ANOM if an else 'Filtrado' if inv.filt[i] else 'Sin filtrar')
    ax.set(xlim=(1800, 900), ylim=(-.02, 1.35) if rec else (-.02, .46), xlabel='Número de onda (cm$^{-1}$)', ylabel='Absorbancia (sin procesar)',
           title=f'{ROT[m]}, escala completa' if rec else f'{ROT[m]}' + (' (EVISCERADA 1 se sale de la escala)' if m == 'EVISCERADA' else ''))
    h, l = ax.get_legend_handles_labels(); u = dict(zip(l, h)); ax.legend(u.values(), u.keys(), fontsize=8.5, loc='upper center', framealpha=.9)
fig.suptitle('22-12-2026, MirrIR: espectros crudos, 3 mediciones por condición (una preparación cada una)')
fig.savefig(F / '1_espectros_crudos.png'); plt.close(fig)

D = blocks_for(dict(sg=(11, 3, 2), base=None, norm='snv'), '1900-900')      # mismo orden que el repositorio: SG, recorte, SNV
fig, axs = plt.subplots(1, 2, figsize=(12.5, 5.8), layout='constrained')
pca = []
for ax, usar, tit in ((axs[0], np.ones(20, bool), 'Con EVISCERADA 1'), (axs[1], sin.values, 'Sin EVISCERADA 1')):
    X = preprocess_blocks(x, Y[usar], D)[1]; g = inv[usar].reset_index(drop=True)
    U, s, _ = np.linalg.svd(X - X.mean(0), full_matrices=False); P = U * s; ve = 100 * s**2 / (s**2).sum()
    for cnd in ORDEN:
        k = g.index[g.cond == cnd]; bs, fl = g.base[k[0]], g.filt[k[0]]
        ax.scatter(P[k, 0], P[k, 1], c=COL[bs], marker='s' if bs == 'BLANCO BPW' else '^' if fl else 'o', s=75, alpha=.8, edgecolor='white', lw=.8,
                   label=ROT[bs] + (' filtrado' if fl else ''))
    if usar.all():
        i = g.index[g.hoja == ANOM][0]; ax.scatter(P[i, 0], P[i, 1], s=260, facecolor='none', edgecolor='black', lw=1.4)
        ax.annotate(ANOM, P[i, :2], xytext=(0, 16), textcoords='offset points', ha='center')
    ax.set(xlabel=f'PC1 ({ve[0]:.0f} %)', ylabel=f'PC2 ({ve[1]:.0f} %)', title=tit); ax.margins(.15)
    pca.append(g[['hoja', 'cond']].assign(pca=tit, PC1=P[:, 0], PC2=P[:, 1], var_PC1=ve[0], var_PC2=ve[1]))
h, l = axs[0].get_legend_handles_labels(); fig.legend(h, l, loc='outside lower center', ncols=4, frameon=False)
fig.suptitle('PCA EXPLORATORIA, cadena D (SG 11,3, 2.ª derivada, SNV, 1900–900 cm$^{-1}$)\nLos 3 puntos de cada condición son una sola preparación; condición y hora están confundidas')
fig.savefig(F / '2_pca_exploratoria.png'); plt.close(fig)
pd.concat(pca).round(3).to_csv(T / 'pca_coordenadas.csv', index=False, encoding='utf-8-sig')

fig, axs = plt.subplots(2, 1, figsize=(10.5, 7.8), sharex=True, layout='constrained')
for ax, m, yl in ((axs[0], 'CO2_2300_2400', 'CO$_2$: máx − mín en\n2300–2400 cm$^{-1}$'), (axs[1], 'altura_1640', 'Máximo en 1620–1680 cm$^{-1}$\nsobre la línea base')):
    for cnd in ORDEN:
        g = inv[inv.cond == cnd]; bs = g.base.iloc[0]; fl = g.filt.iloc[0]
        ax.scatter(g.hora, g[m], c=COL[bs], marker='s' if bs == 'BLANCO BPW' else '^' if fl else 'o', s=70, edgecolor='white', lw=.8, label=ROT[bs] + (' filtrado' if fl else ''))
    a = inv[~sin].iloc[0]; ax.annotate(ANOM, (a.hora, a[m]), xytext=(-10, 0), textcoords='offset points', ha='right', va='center', fontsize=9)
    ax.set_ylabel(yl); ax.set_ylim(0)
axs[1].xaxis.set_major_formatter(mdates.DateFormatter('%H:%M')); axs[1].set_xlabel('Hora de medición (22-12-2026)')
h, l = axs[0].get_legend_handles_labels(); fig.legend(h, l, loc='outside lower center', ncols=4, frameon=False)
fig.suptitle('Cada condición se midió en un bloque seguido: condición y hora están confundidas')
fig.savefig(F / '3_co2_y_1640_contra_hora.png'); plt.close(fig)

for f in sorted(T.glob('*.csv')): print(f'\n{f.name}\n{pd.read_csv(f).to_string(index=False)}')
