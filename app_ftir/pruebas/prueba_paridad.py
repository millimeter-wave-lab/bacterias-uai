"""Comprueba que la app y el dashboard dan lo mismo: ejecuta core.js en Node y compara con el motor.

Es la prueba que justifica la app: el dashboard ya está validado, así que lo que esta aplicación debe
garantizar es que no se desvía de él. Compara, sobre espectros reales, el preprocesamiento por bloques
(con y sin corrección de vapor), la varianza del PCA, T², Q, sus límites y el LOF. No exige igualdad
exacta: ver TOLERANCIA, que explica de dónde salen las diferencias que quedan.

Necesita Node y el repositorio microorganismos-uai con sus node_modules (npm ci en dashboard_ftir).
Si no están, lo dice y no falla: no puede comprobar nada, pero tampoco hay nada roto.

Uso (desde app_ftir):  ..\\.venv\\Scripts\\python -B pruebas\\prueba_paridad.py
"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from FTIR_Datos import planillas
from FTIR_Motor import motor

CASOS = {
    'D (sin vapor)': [
        {'type': 'sg', 'params': {'window': 11, 'poly': 3, 'deriv': 2}},
        {'type': 'crop', 'params': {'ranges': '1900-900'}},
        {'type': 'norm', 'params': {'method': 'snv'}}],
    'A (con vapor)': [
        {'type': 'vapor', 'params': {}},
        {'type': 'sg', 'params': {'window': 15, 'poly': 3, 'deriv': 1}},
        {'type': 'crop', 'params': {'ranges': '1700-1600'}},
        {'type': 'norm', 'params': {'method': 'snv'}}],
    'línea base y MSC': [
        {'type': 'baseline', 'params': {'method': 'linear'}},
        {'type': 'crop', 'params': {'ranges': '1800-900'}},
        {'type': 'norm', 'params': {'method': 'msc'}}],
}
# No es 0 a propósito: core.js invierte la beta por bisección (80 pasos) donde scipy la resuelve, y el
# vapor pasa por un SVD y una pseudoinversa distintos. Medido, eso deja diferencias de 1e-8 a 1e-9
# relativas, cinco órdenes por debajo de la cuarta cifra de la absorbancia. Más que esto sería otro cálculo.
TOLERANCIA = 1e-6


def buscar_core():
    for ruta in (RAIZ.parent/'microorganismos-uai'/'dashboard_ftir', RAIZ.parent.parent/'dashboard_ftir'):
        if (ruta/'src'/'core.js').exists() and (ruta/'node_modules'/'ml-matrix').exists():
            return ruta/'src'/'core.js'
    return None


def main():
    core = buscar_core()
    if core is None:
        print('SIN COMPROBAR: falta microorganismos-uai/dashboard_ftir con node_modules '
              '(npm ci en esa carpeta).')
        return 0
    if shutil.which('node') is None:
        print('SIN COMPROBAR: no hay node en el PATH.')
        return 0

    lista, carpeta = planillas.listar()
    nombre = sys.argv[1] if len(sys.argv) > 1 else '2711_E_M.xlsx'
    elegida = next((p for p in lista if p.ruta.name == nombre), None)
    if elegida is None:
        print(f'SIN COMPROBAR: no encontré {nombre} en {carpeta}.')
        return 0
    espectros = planillas.abrir(elegida)
    hojas = sorted(espectros)
    x = espectros[hojas[0]][0]
    Y = np.vstack([espectros[h][1] for h in hojas])
    print(f'{elegida.nombre}: {len(hojas)} espectros de {len(x)} puntos')

    inv = planillas.inventario()
    grupos = []
    for hoja in hojas:
        fila = planillas.metadatos(inv, elegida.nombre, hoja) or {}
        grupos.append('|'.join(str(fila.get(c) or '') for c in
                               ('tipo', 'conc_log10_nominal', 'portaobjetos', 'medio')) or 'sin ficha')
    reparto = {g: grupos.count(g) for g in dict.fromkeys(grupos)}
    print('grupos para el criterio por grupo: ' +
          ', '.join(f'{g.replace("|", " ")} ({n})' for g, n in reparto.items()))

    trabajo = Path(tempfile.mkdtemp(prefix='paridad_ftir_'))
    try:
        (trabajo/'entrada.json').write_text(json.dumps({
            'x': x.tolist(), 'Y': Y.tolist(),
            'casos': [{'nombre': n, 'bloques': b, 'grupos': grupos, 'gmin': 4}
                      for n, b in CASOS.items()]}), encoding='utf-8')
        r = subprocess.run(['node', str(RAIZ/'pruebas'/'paridad.mjs'), str(core), str(trabajo)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print('FALLÓ el lado JavaScript:')
            print((r.stderr or r.stdout)[-1500:])
            return 1
        js = json.loads((trabajo/'salida_js.json').read_text(encoding='utf-8'))
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)

    problemas = []
    for nombre_caso, bloques in CASOS.items():
        j = js[nombre_caso]
        xr, X = motor.aplicar(x, Y, pasos=bloques)
        p = motor.pca(X, k=5)
        st = motor.estadisticos_outliers(X, k=3, alpha=0.05)
        l = motor.lof(p.scores[:, :3], k=5)
        zd, zc, saltados = motor.atipicos_por_grupo(p.scores[:, :3], X, grupos, minimo=4)

        if len(xr) != j['n_puntos']:
            problemas.append(f'{nombre_caso}: {len(xr)} puntos contra {j["n_puntos"]} del dashboard')
            continue
        escala = max(abs(np.asarray(j['X'])).max(), 1e-12)
        difs = {
            'espectros procesados': abs(X - np.asarray(j['X'])).max()/escala,
            'varianza explicada': abs(p.varianza[:len(j['evr'])] - np.asarray(j['evr'])).max(),
            'T²': abs(st['t2'] - np.asarray(j['t2'])).max()/max(abs(np.asarray(j['t2'])).max(), 1e-12),
            'Q': abs(st['q'] - np.asarray(j['q'])).max()/max(abs(np.asarray(j['q'])).max(), 1e-12),
            'LOF': abs(l - np.asarray(j['lof'])).max()/max(abs(np.asarray(j['lof'])).max(), 1e-12),
            'límite de T²': abs(st['t2lim'] - j['t2lim'])/max(abs(j['t2lim']), 1e-12),
            'límite de Q': abs(st['qlim'] - j['qlim'])/max(abs(j['qlim']), 1e-12),
        }
        if j.get('pdist') is not None:
            jd, jc = np.asarray(j['pdist'], float), np.asarray(j['pcorr'], float)
            # Los grupos saltados son NaN en los dos lados: se comparan los que sí se evaluaron.
            vivos = np.isfinite(jd)
            if vivos.sum() != np.isfinite(zd).sum():
                problemas.append(f'{nombre_caso}: evalúa {int(np.isfinite(zd).sum())} espectros por '
                                 f'grupo y el dashboard {int(vivos.sum())}')
            if saltados != j['saltados']:
                problemas.append(f'{nombre_caso}: salta {saltados} grupos y el dashboard '
                                 f'{j["saltados"]}')
            if vivos.any():
                difs['grupo: distancia'] = (abs(zd[vivos] - jd[vivos]).max()
                                            / max(abs(jd[vivos]).max(), 1e-12))
                difs['grupo: correlación'] = (abs(zc[vivos] - jc[vivos]).max()
                                              / max(abs(jc[vivos]).max(), 1e-12))
        peor = max(difs, key=difs.get)
        print(f'{nombre_caso}: {len(xr)} puntos {xr[0]:.2f}–{xr[-1]:.2f} cm⁻¹ · '
              f'PC1 {p.varianza[0]*100:.2f} % (dashboard {j["evr"][0]*100:.2f} %) · '
              f'mayor diferencia {difs[peor]:.2e} en {peor}')
        for que, d in difs.items():
            if not np.isfinite(d) or d > TOLERANCIA:
                problemas.append(f'{nombre_caso}: {que} difiere en {d:.3e}')

    if problemas:
        print('NO COINCIDEN:')
        for p_ in problemas:
            print(f'  - {p_}')
        return 1
    print(f'OK: la app y el dashboard coinciden en los {len(CASOS)} casos (tolerancia {TOLERANCIA:g}).')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
