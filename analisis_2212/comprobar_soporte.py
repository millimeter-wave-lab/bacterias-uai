"""¿Es EVISCERADA 1 el soporte y no la muestra? Correlación de Pearson en 700-1800 cm-1, sin preprocesar, contra los
portaobjetos vacíos (hojas PO) de `uc christus_1512.xlsx`. Es un diagnóstico del portaobjetos, no una comparación de muestras.
Uso, desde la raíz de bacterias-uai:  .venv/Scripts/python analisis_2212/comprobar_soporte.py"""
import pathlib, sys
import numpy as np, openpyxl, pandas as pd
R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / '.claude/skills/ftir-datos/scripts'))
from construir_cache import leer_hoja


def leer(nombre):
    wb = openpyxl.load_workbook(R / 'ftir_jasco/data' / nombre, read_only=True, data_only=True)
    return {ws.title: leer_hoja(ws) for ws in wb.worksheets}


muestras = leer('2212.xlsx'); po = {k: v for k, v in leer('uc christus_1512.xlsx').items() if k.startswith('PO ')}
x = muestras['EVISCERADA 1'][0]; q = (x >= 700) & (x <= 1800); a902 = np.abs(x - 902).argmin()
r = lambda a, b: np.corrcoef(a[q], b[q])[0, 1]
d = pd.DataFrame([dict(archivo='2212', hoja=h, A_902=y[a902], **{f'r_{k}': r(y, p) for k, (_, p) in po.items()})
                  for h, (_, y) in muestras.items()])
# espectros rotulados MIRRIR del inventario principal que se parecen al vidrio
c = np.load(R / '.cache_ftir/spectra_both.npz')
inv = pd.read_csv(R / 'microorganismos-uai/inventario_datos/inventario_espectros_FTIR.csv', dtype={'archivo': str})
rv = np.array([r(y, po['PO NORMAL 1'][1]) for y in c['Y']]); m = (inv.portaobjetos == 'MIRRIR') & (rv > .95)
otros = inv.loc[m, ['archivo', 'hoja']].assign(A_902=c['Y'][m][:, a902], **{'r_PO NORMAL 1': rv[m]})
d = pd.concat([d, otros], ignore_index=True).round(3)
d.to_csv(pathlib.Path(__file__).parent / 'tablas/soporte_vidrio.csv', index=False, encoding='utf-8'); print(d.to_string())
