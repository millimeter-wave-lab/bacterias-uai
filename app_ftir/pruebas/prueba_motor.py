"""Comprueba el motor sin interfaz: que la copia de ftir_chain no se quedó atrás y que el cálculo cuadra.

Uso (desde app_ftir):  ..\\.venv\\Scripts\\python -B pruebas\\prueba_motor.py
"""

import hashlib
from pathlib import Path
import sys

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from FTIR_Datos import planillas
from FTIR_Motor import motor


ORIGINAL = RAIZ.parent/'microorganismos-uai'/'analisis_cadenas_por_escenario'/'ftir_chain.py'
COPIA = RAIZ/'FTIR_Motor'/'ftir_chain.py'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def main():
    if ORIGINAL.is_file():
        assert sha(ORIGINAL) == sha(COPIA), (
            f'la copia de ftir_chain.py ya no coincide con la del repositorio '
            f'({sha(COPIA)} contra {sha(ORIGINAL)}). Cópiala de nuevo antes de seguir.')
        print(f'ftir_chain: copia al día ({sha(COPIA)})')
    else:
        print('ftir_chain: el repositorio no está a mano, no se pudo comparar')

    lista, _carpeta = planillas.listar()
    elegida = next((p for p in lista if p.ruta.name == '2711_E_M.xlsx'), lista[0])
    esp = planillas.abrir(elegida)
    hojas = list(esp)
    x = esp[hojas[0]][0]
    Y = np.vstack([esp[h][1] for h in hojas])
    print(f'{elegida.ruta.name}: {Y.shape[0]} espectros de {Y.shape[1]} puntos')

    xr, X = motor.aplicar(x, Y, **{k: v for k, v in motor.CADENAS['D'].items() if k != 'etiqueta'})
    assert xr.min() >= 900 - 2 and xr.max() <= 1900 + 2, f'recorte fuera de rango: {xr.min()}–{xr.max()}'
    assert X.shape == (len(hojas), len(xr)), f'forma inesperada {X.shape}'
    assert np.isfinite(X).all(), 'el preprocesamiento dejó valores no finitos'
    # SNV: cada espectro queda con media 0 y desviación 1
    assert np.allclose(X.mean(axis=1), 0, atol=1e-9), 'SNV no centró'
    assert np.allclose(X.std(axis=1, ddof=1), 1, atol=1e-9), 'SNV no escaló'
    print(f'cadena D: {len(xr)} puntos, {xr.min():.0f}–{xr.max():.0f} cm-1, SNV correcta')

    p = motor.pca(X, k=3)
    assert p.scores.shape == (len(hojas), 3), f'scores {p.scores.shape}'
    assert abs(p.varianza.sum() - 1) < 0.5 and (np.diff(p.varianza) <= 1e-12).all(), 'varianza mal ordenada'
    # Los scores reconstruyen los datos centrados con todas las componentes
    completo = motor.pca(X, k=min(X.shape))
    recon = completo.scores @ completo.cargas + completo.media
    assert np.allclose(recon, X, atol=1e-8), 'la reconstrucción del PCA no cuadra'
    print(f'PCA: PC1 {p.varianza[0]*100:.1f} %, PC2 {p.varianza[1]*100:.1f} %, reconstrucción exacta')

    mitad = len(X)//2
    s = motor.separacion(p.scores[:mitad], p.scores[mitad:])
    assert np.isfinite(s) and s >= 0, f'separación inválida: {s}'
    igual = motor.separacion(p.scores[:mitad], p.scores[:mitad])
    assert igual == 0 or np.isnan(igual), f'un grupo contra sí mismo debería dar 0, dio {igual}'
    print(f'separación entre las dos mitades: {s:.2f}')

    e = motor.elipse(p.scores[:, :2])
    assert e is not None and e.shape[1] == 2 and len(e) == 60, 'elipse mal formada'
    assert motor.elipse(p.scores[:2, :2]) is None, 'con dos puntos no debería haber elipse'
    print('elipse: 60 vértices')

    avisos = motor.mezcla_prohibida([{'portaobjetos': 'MIRRIR', 'medio': 'BPW'},
                                     {'portaobjetos': 'NORMAL', 'medio': 'BPW'}])
    assert len(avisos) == 1 and 'portaobjetos' in avisos[0], f'avisos: {avisos}'
    assert not motor.mezcla_prohibida([{'portaobjetos': 'MIRRIR', 'medio': 'BPW'}]*3)
    print(f'aviso de mezcla: {avisos[0]}')

    print('OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
