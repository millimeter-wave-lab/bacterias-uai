"""Comprueba la estadística contra las tablas ya publicadas del repositorio.

Lo que valida: que la app elija las mismas preparaciones, construya la misma matriz con la cadena D y
calcule la misma silueta que `analisis_escenarios_por_dia/datos/esc2_resumen.csv`. Si esto coincide,
las cifras de la pestaña Análisis son las del proyecto y no una segunda versión paralela.

El p no se compara: el barrido lo sacó de 300 permutaciones al azar y depende de la semilla. La
silueta sí es determinista.

Uso (desde app_ftir):  ..\\.venv\\Scripts\\python -B pruebas\\prueba_estadistica.py
"""

import csv
from pathlib import Path
import sys

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from FTIR_Datos import planillas
from FTIR_Motor import estadistica as est
from FTIR_Motor import motor

# (fecha, portaobjetos, medio, clases) -> silueta con la cadena D que publica esc2_resumen.csv
CASOS = [
    # un escenario que NO es evaluable: 1 preparación de blanco contra 5, el p mínimo es 0,17
    ('2026-10-08 | MIRRIR SF | par BL-ST', '2026-10-08', 'MIRRIR', 'SF',
     ('Blanco', 'Salmonella (ST)')),
    ('2026-10-08 | MIRRIR SF | par ST-EC', '2026-10-08', 'MIRRIR', 'SF',
     ('Salmonella (ST)', 'E. coli (EC)')),
    # y uno que sí lo es: 4 preparaciones por clase, 70 asignaciones distintas, p mínimo 0,029
    ('2026-11-25 | MIRRIR BPW | par ST-EC', '2026-11-25', 'MIRRIR', 'BPW',
     ('Salmonella (ST)', 'E. coli (EC)')),
]
TOLERANCIA = 1e-6


def resumen_publicado():
    for base in (RAIZ.parent/'microorganismos-uai', RAIZ.parent.parent/'microorganismos-uai'):
        ruta = base/'analisis_escenarios_por_dia'/'datos'/'esc2_resumen.csv'
        if ruta.exists():
            with ruta.open(encoding='utf-8') as f:
                return {fila['id']: fila for fila in csv.DictReader(f)}, ruta
    return None, None


def espectros_de(inv, filas):
    """Carga de las planillas los espectros de esas filas del inventario, en el mismo orden."""
    lista, _carpeta = planillas.listar()
    por_nombre = {}
    for p in lista:
        por_nombre[p.nombre] = p
        por_nombre[p.nombre.rstrip('_')] = p
    cache = {}
    x = None
    Y = []
    for f in filas:
        nombre = f['archivo']
        p = por_nombre.get(nombre) or por_nombre.get(nombre.rstrip('_'))
        if p is None:
            raise FileNotFoundError(f'no encuentro la planilla {nombre}')
        if p.nombre not in cache:
            cache[p.nombre] = planillas.abrir(p)
        hojas = cache[p.nombre]
        if f['hoja'] not in hojas:
            raise KeyError(f'{nombre}: no está la hoja «{f["hoja"]}»')
        xi, yi = hojas[f['hoja']]
        if x is None:
            x = xi
        Y.append(yi)
    return x, np.vstack(Y)


def main():
    publicado, ruta = resumen_publicado()
    if publicado is None:
        print('SIN COMPROBAR: no encuentro esc2_resumen.csv del repositorio microorganismos-uai.')
        return 0
    inv = planillas.inventario()
    if not inv:
        print('SIN COMPROBAR: no encuentro el inventario del proyecto.')
        return 0
    print(f'tabla de referencia: {ruta.name} con {len(publicado)} escenarios')

    problemas = []
    for ident, fecha, slide, medio, clases in CASOS:
        if ident not in publicado:
            problemas.append(f'{ident}: no está en la tabla publicada')
            continue
        esperada = float(publicado[ident]['sil_default'])
        filas = [f for f in inv.values()
                 if str(f.get('fecha', ''))[:10] == fecha and f.get('portaobjetos') == slide
                 and f.get('medio') == medio and f.get('tipo') in clases]
        if not filas:
            problemas.append(f'{ident}: ninguna fila del inventario calza')
            continue
        try:
            x, Y = espectros_de(inv, filas)
        except (FileNotFoundError, KeyError) as e:
            print(f'{ident}: SIN COMPROBAR ({e})')
            continue

        # cadena D, igual que el DEFAULT del barrido: SG(11,3) 2ª derivada → 1900-900 → SNV
        _xr, X = motor.aplicar(x, Y, sg=(11, 3, 2), norm='snv', rango='1900-900')
        grupos = [f['tipo'] for f in filas]
        preps = [est.preparacion(f) for f in filas]
        r = est.analizar(X.astype(np.float32), grupos, preps, semilla=1)

        n_pub, u_pub = int(publicado[ident]['n']), int(publicado[ident]['U'])
        dif = abs(r['silueta'] - esperada)
        print(f'{ident}')
        print(f'   espectros {r["n_espectros"]} (publicado {n_pub}) · preparaciones '
              f'{len(r["preparaciones"])} (publicado {u_pub}) · '
              f'{publicado[ident]["units_por_clase"]} por clase')
        print(f'   silueta {r["silueta"]:.6f} contra {esperada:.6f} publicada · diferencia {dif:.2e}')
        print(f'   p mínimo {r["p_min"]:.4f} ({publicado[ident]["p_min"][:6]} publicado) · '
              f'evaluable: {"sí" if r["evaluable"] else "no"} · '
              f'p {r["p"]:.4f} {"exacto" if r["p_exacto"] else "por muestreo"}')
        if r['evaluable']:
            cl = est.clasificar(r['Z'], r['yi'], r['uidx'], r['ul'])
            if cl['posible']:
                print(f'   dejando fuera una preparación: exactitud balanceada {cl["ba"]:.3f} '
                      f'(azar {cl["azar"]:.2f})')
            else:
                print(f'   sin clasificación: {cl["motivo"]}')
        if r['n_espectros'] != n_pub:
            problemas.append(f'{ident}: {r["n_espectros"]} espectros contra {n_pub} publicados')
        if len(r['preparaciones']) != u_pub:
            problemas.append(f'{ident}: {len(r["preparaciones"])} preparaciones contra {u_pub}')
        if abs(r['p_min'] - float(publicado[ident]['p_min'])) > 1e-6:
            problemas.append(f'{ident}: p mínimo {r["p_min"]:.6f} contra '
                             f'{float(publicado[ident]["p_min"]):.6f} publicado')
        if dif > TOLERANCIA:
            problemas.append(f'{ident}: la silueta difiere en {dif:.3e}')

    if problemas:
        print('NO COINCIDE:')
        for p_ in problemas:
            print(f'  - {p_}')
        return 1
    print(f'OK: la app reproduce la silueta publicada en los {len(CASOS)} escenarios.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
