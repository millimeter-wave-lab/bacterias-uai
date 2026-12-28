"""Compara entre sí las muestras del 22-12-2026, caso por caso. Solo esta fecha (indicación del usuario, 28-12-2026).

Uso, desde la raíz de bacterias-uai:  .venv/Scripts/python analisis_2212/comparar_2212.py

Las 3 mediciones de cada condición son del MISMO depósito: su dispersión es repetibilidad de la medición, no
variación entre muestras. Por eso no hay p ni clasificadores.
FIJADO DESPUÉS DEL VISTAZO Y ANTES DE CALCULAR ESTAS DISTANCIAS: dos representaciones (SNV 1800-900 y cadena D 1900-900); distancia = RMS de la
diferencia entre espectros; «supera la repetibilidad» = la MENOR distancia entre condiciones es mayor que la MAYOR
distancia dentro de cualquiera de las dos. EVISCERADA 1 queda fuera (no parece la muestra); se tabula aparte con ella.
"""
import itertools, pathlib, sys
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np, openpyxl, pandas as pd
AQUI = pathlib.Path(__file__).resolve().parent; RAIZ = AQUI.parent
sys.path[:0] = [str(RAIZ / '.claude/skills/ftir-datos/scripts'), str(RAIZ / 'microorganismos-uai/analisis_cadenas_por_escenario')]
from construir_cache import leer_hoja
from ftir_chain import normalize, preprocess_blocks
from ftir_sweep import blocks_for

T, F = AQUI / 'tablas', AQUI / 'figuras'; ANOM = 'EVISCERADA 1'
wb = openpyxl.load_workbook(RAIZ / 'ftir_jasco/data/2212.xlsx', read_only=True, data_only=True)
esp = {ws.title: r for ws in wb.worksheets if (r := leer_hoja(ws)) is not None}; wb.close()
hojas = np.array(list(esp)); assert len(hojas) == 20
x = esp[hojas[0]][0]; Y = np.vstack([esp[h][1] for h in hojas])
cond = np.array([h.rsplit(' ', 1)[0].strip() for h in hojas]); sin = hojas != ANOM
w = lambda a, b: (x >= a) & (x <= b); v = w(900, 1800)
REP = {'SNV 1800-900': normalize(Y[:, v], x[v], 'snv'),
       'cadena D 1900-900': preprocess_blocks(x, Y, blocks_for(dict(sg=(11, 3, 2), base=None, norm='snv'), '1900-900'))[1]}
M = ['PLUMAS', 'EVISCERADA', 'FRIA']; BL = 'BLANCO BPW'
CASOS = ([('Filtrado contra sin filtrar', m, f'{m} FILTRADO') for m in M] +
         [('Entre muestras, sin filtrar', a, b) for a, b in itertools.combinations(M, 2)] +
         [('Entre muestras, filtradas', f'{a} FILTRADO', f'{b} FILTRADO') for a, b in itertools.combinations(M, 2)] +
         [('Contra el blanco BPW', c, BL) for m in M for c in (m, f'{m} FILTRADO')])

def dist(S, i, j): return np.sqrt(((S[i] - S[j])**2).mean())
def comparar(usar):
    out = []
    for caso, a, b in CASOS:
        i, j = np.where((cond == a) & usar)[0], np.where((cond == b) & usar)[0]; f = dict(caso=caso, A=a, B=b, n=f'{len(i)} y {len(j)}')
        for k, S in REP.items():
            ent = [dist(S, p, q) for p in i for q in j]
            den = [dist(S, p, q) for g in (i, j) for p, q in itertools.combinations(g, 2)]
            f |= {f'{k}: entre (mediana)': np.median(ent), f'{k}: entre (mín)': min(ent), f'{k}: dentro (máx)': max(den),
                  f'{k}: razón mín/máx': min(ent) / max(den), f'{k}: supera la repetibilidad': 'sí' if min(ent) > max(den) else 'no'}
        out.append(f)
    return pd.DataFrame(out)
R = comparar(sin); R.round(3).to_csv(T / 'e_comparacion_casos.csv', index=False, encoding='utf-8-sig')
comparar(sin | True).round(3).to_csv(T / 'e_comparacion_casos_con_eviscerada1.csv', index=False, encoding='utf-8-sig')

# dónde difieren: ventanas de la tabla de bandas ya usada, alturas en absorbancia; rangos que no se tocan
l0 = Y[:, w(1750, 1800)].min(1); H = pd.DataFrame({n: Y[:, w(*r)].max(1) - l0 for n, r in {'1640': (1620, 1680), '1581': (1570, 1595),
    '1540': (1520, 1565), '1402': (1390, 1415), '1080': (1040, 1115), '2920': (2900, 2940), '3300': (3200, 3400)}.items()})
H['1640/1581'] = H['1640'] / H['1581']; H['1080/1581'] = H['1080'] / H['1581']
filas = []
for caso, a, b in CASOS:
    p, q = H[(cond == a) & sin], H[(cond == b) & sin]
    for m in H: filas.append(dict(caso=caso, A=a, B=b, medida=m, mediana_A=p[m].median(), mediana_B=q[m].median(), cambio_pct=100 * (q[m].median() / p[m].median() - 1),
                                  rangos_separados='sí' if p[m].max() < q[m].min() or q[m].max() < p[m].min() else 'no'))
Bd = pd.DataFrame(filas); Bd.round(3).to_csv(T / 'f_bandas_por_caso.csv', index=False, encoding='utf-8-sig')

# deriva dentro del mismo depósito: medición 1, 2, 3
H.assign(hoja=hojas, cond=cond, medicion=[h[-1] for h in hojas]).groupby('cond')[['1640', '1581', '1080', '3300']].agg(lambda s: ' → '.join(f'{z:.3f}' for z in s)).to_csv(T / 'g_deriva_mismo_deposito.csv', encoding='utf-8-sig')

# ---------- figura ----------
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False, 'savefig.dpi': 150, 'axes.grid': True, 'grid.color': '#e6e6e6', 'axes.axisbelow': True})
COL = {'PLUMAS': '#0072B2', 'EVISCERADA': '#D55E00', 'FRIA': '#009E73'}; ROT = {'PLUMAS': 'Plumas', 'EVISCERADA': 'Eviscerada', 'FRIA': 'Fría'}
S = REP['SNV 1800-900']; xv = x[v]
def linea(ax, c, color, ls, lab):
    for n, i in enumerate(np.where((cond == c) & sin)[0]): ax.plot(xv, S[i], color=color, ls=ls, lw=1.2, label=lab if n == 0 else None)
fig, axs = plt.subplots(2, 3, figsize=(14, 8), sharex=True, sharey=True, layout='constrained')
for ax, m in zip(axs[0], M):
    linea(ax, m, COL[m], '-', 'Sin filtrar'); linea(ax, f'{m} FILTRADO', 'black', '--', 'Filtrado'); ax.set_title(f'{ROT[m]}: filtrado contra sin filtrar')
for ax, suf, tit in ((axs[1, 0], '', 'Las tres muestras, sin filtrar'), (axs[1, 1], ' FILTRADO', 'Las tres muestras, filtradas')):
    for m in M: linea(ax, m + suf, COL[m], '-', ROT[m])
    ax.set_title(tit)
ax = axs[1, 2]; linea(ax, BL, '#777777', '-', 'Blanco BPW'); linea(ax, 'PLUMAS', COL['PLUMAS'], '-', 'Plumas sin filtrar'); linea(ax, 'FRIA', COL['FRIA'], '-', 'Fría sin filtrar'); ax.set_title('Contra el blanco BPW')
for ax in axs.flat: ax.set_xlim(1800, 900); ax.legend(fontsize=8.5, loc='upper center', bbox_to_anchor=(.6, 1))
for ax in axs[1]: ax.set_xlabel('Número de onda (cm$^{-1}$)')
for ax in axs[:, 0]: ax.set_ylabel('Absorbancia normalizada (SNV)')
fig.suptitle('22-12-2026, MirrIR: forma de los espectros, caso por caso. Cada línea es una medición; las de una condición son del mismo depósito. Sin EVISCERADA 1')
fig.savefig(F / '4_comparacion_por_caso.png'); plt.close(fig)

pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
for k in REP: print('\n', k); print(R[['caso', 'A', 'B', 'n'] + [c for c in R if c.startswith(k)]].rename(columns=lambda c: c.replace(k + ': ', '')).round(3).to_string(index=False))
print(Bd.assign(t=Bd.cambio_pct.round(0).astype(int).astype(str) + np.where(Bd.rangos_separados == 'sí', '*', '')).pivot_table(index=['caso', 'A', 'B'], columns='medida', values='t', aggfunc='first', sort=False).to_string())
print(open(T / 'g_deriva_mismo_deposito.csv', encoding='utf-8-sig').read())
