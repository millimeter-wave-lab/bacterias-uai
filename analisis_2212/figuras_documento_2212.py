"""Figuras del Google Doc del 22-12-2026: los mismos datos que 5, 6, 7, 9, 10 y 11, a un tamaño legible en una página vertical.

Uso, desde la raíz de bacterias-uai:  .venv/Scripts/python analisis_2212/figuras_documento_2212.py
No calcula nada nuevo. Salida: figuras/documento/.
"""
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()): from tres_muestras_2212 import *
D = F / 'documento'; D.mkdir(exist_ok=True)
plt.rcParams.update({'font.size': 12, 'axes.titlesize': 12.5, 'legend.fontsize': 10.5, 'savefig.dpi': 170})
coma = lambda r: f'{r:.2f}'.replace('.', ',')
def guardar(fig, n): fig.savefig(D / n); plt.close(fig)

fig, axs = plt.subplots(2, 1, figsize=(10, 8.6), sharex=True, layout='constrained')
for ax, (k, suf) in zip(axs, SUF.items()):
    for m in M:
        A = S[(cond == m + suf) & ~anom]; ax.fill_between(x[v], A.min(0), A.max(0), color=COL[m], alpha=.2, lw=0); ax.plot(x[v], A.mean(0), color=COL[m], lw=1.9, label=ROT[m])
    for b in (1640, 1581, 1402, 1080): ax.axvline(b, color='#999', lw=.8, ls=':'); ax.text(b, 1.0, f' {b}', transform=ax.get_xaxis_transform(), fontsize=10.5, color='#555', va='top')
    ax.set(xlim=(1800, 900), title=k.capitalize(), ylabel='Absorbancia normalizada'); ax.legend(loc='upper center', bbox_to_anchor=(.6, .93))
axs[1].set_xlabel('Número de onda (cm$^{-1}$)'); guardar(fig, 'A_espectros.png')

fig, axs = plt.subplots(1, 2, figsize=(10, 6), layout='constrained')
for ax, (caso, (A, quien)) in zip(axs, CASOS.items()):
    sel = quien & ~anom; c = cond[sel]; P, ve, _ = pca(cadD(A[sel])[1]); gs = [g for g in ORDEN if g in c]
    for g in gs: nube(ax, P, c, g)
    ejes(ax, ve, f'{caso.capitalize()} del blanco')
h, l = axs[0].get_legend_handles_labels(); fig.legend(h, l, loc='outside lower center', ncols=4, frameon=False, columnspacing=1.2, handletextpad=.3); guardar(fig, 'B_todas.png')

fig, axs = plt.subplots(1, 3, figsize=(10, 4.2), layout='constrained')
for ax, m in zip(axs, M):
    s = np.isin(cond, [m, f'{m} FILTRADO']) & ~anom; Z = cadD(Y[s])[1]; P, ve, _ = pca(Z); c = cond[s]
    for g in (m, f'{m} FILTRADO'): nube(ax, P, c, g)
    ejes(ax, ve, f'{ROT[m]}\nseparación {coma(razon(Z, c == m, c != m))}')
h = [plt.Line2D([], [], marker=k, ls='', ms=8, mfc=f, mec='#444', label=t) for k, f, t in (('o', '#444', 'Sin filtrar'), ('^', 'white', 'Filtrada'))]
fig.legend(handles=h, loc='outside lower center', ncols=2, frameon=False); guardar(fig, 'C_filtrada_contra_sin_filtrar.png')

fig, axs = plt.subplots(1, 3, figsize=(10, 3.9), sharey=True, layout='constrained'); w9 = (x >= 900) & (x <= 1800)
for ax, m in zip(axs, M):
    a, b = Yb[(cond == m) & ~anom][:, w9], Yb[cond == f'{m} FILTRADO'][:, w9]; d = (b[:, None] - a[None]).reshape(-1, w9.sum())
    ax.axhline(0, color='#888', lw=.8); ax.fill_between(x[w9], d.min(0), d.max(0), color=COL[m], alpha=.22, lw=0); ax.plot(x[w9], b.mean(0) - a.mean(0), color=COL[m], lw=1.9)
    ax.set(xlim=(1800, 900), title=ROT[m], xticks=(1700, 1500, 1300, 1100), xlabel='Número de onda (cm$^{-1}$)')
axs[0].set_ylabel('Filtrada − sin filtrar\n(absorbancia)'); guardar(fig, 'D_que_cambia.png')

fig, axs = plt.subplots(1, 2, figsize=(10, 5.4), layout='constrained')
for ax, (k, suf) in zip(axs, SUF.items()):
    gs = [m + suf for m in M]; s = np.isin(cond, gs) & ~anom; c = cond[s]; P, ve, _ = pca(cadD(Y[s])[1])
    for g in gs: nube(ax, P, c, g)
    for g in gs:
        q = P[c == g][:, :2]; ab = base(g) == 'EVISCERADA' and not suf   # debajo: arriba está Fría
        ax.annotate(ROT[base(g)], (q[:, 0].mean(), q[:, 1].min() if ab else q[:, 1].max()), xytext=(0, -20 if ab else 11), textcoords='offset points', ha='center', color=COL[base(g)], fontweight='bold')
    ejes(ax, ve, k.capitalize()); q = (P[:, :2].max(0) + P[:, :2].min(0)) / 2; ax.set_aspect('equal', 'box'); ax.set(xlim=(q[0] - 10.5, q[0] + 10.5), ylim=(q[1] - 10.5, q[1] + 10.5))
guardar(fig, 'E_tres_muestras.png')

fig, axs = plt.subplots(1, 3, figsize=(10, 4.2), layout='constrained')
for ax, n in zip(axs, ('1640', '1402', '1080')):
    for i, m in enumerate(M):
        for dx, suf in ((-.17, ''), (.17, ' FILTRADO')):
            h = H[n][(cond == m + suf) & ~anom]; f = bool(suf); ax.plot([i + dx - .12, i + dx + .12], [h.median()] * 2, color=COL[m], lw=2)
            ax.scatter([i + dx] * len(h), h, s=52, marker='^' if f else 'o', facecolor='white' if f else COL[m], edgecolor=COL[m], lw=1.6, zorder=3)
    ax.set_xticks(range(3), [ROT[m] for m in M]); ax.set(title=f'{n} cm$^{{-1}}$', xlim=(-.5, 2.5), ylim=(0, H[n][(cond != BL) & ~anom].max() * 1.08))
axs[0].set_ylabel('Altura de la banda (absorbancia)')
h = [plt.Line2D([], [], marker=k, ls='', ms=8, mfc=f, mec='#444', label=t) for k, f, t in (('o', '#444', 'Sin filtrar'), ('^', 'white', 'Filtrada'))]
fig.legend(handles=h, loc='outside lower center', ncols=2, frameon=False); guardar(fig, 'F_bandas.png')
