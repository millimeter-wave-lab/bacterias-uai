"""Comprueba las sesiones: ida y vuelta, y que el archivo sea el mismo que entiende el dashboard.

Lo que se verifica: que guardar y abrir deje los espectros idénticos bit a bit, que la configuración
de las tres pestañas vuelva como estaba, que el archivo tenga la forma que el dashboard espera
(kind, v, axes, spectra con base64 de Float64) y que un ftir_ajustes_*.json del repositorio se abra
trayendo su cadena.

Uso (desde app_ftir):  ..\\.venv\\Scripts\\python -B pruebas\\prueba_sesion.py
"""

import json
from pathlib import Path
import sys
import tempfile
import tkinter as tk

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from FTIR_Centro import sesion
from FTIR_Centro.app import Centro
from FTIR_Datos import planillas


def cargar(app, nombre):
    lista, _ = planillas.listar()
    p = next(x for x in lista if x.ruta.name == nombre)
    app.almacen.poner(p.nombre, planillas.abrir(p))


def main():
    root = tk.Tk()
    root.attributes('-alpha', 0.0)
    app = Centro(root, Path(__file__).resolve().parent/'.trabajo')
    app.tabs.select(1)
    root.update()

    cargar(app, '2711_E_M.xlsx')
    root.update()

    # una configuración que no sea la de fábrica, para notar si no vuelve
    cl = app.clusters
    cl.editor.nuevo.set('corrección de vapor')
    cl.editor.anadir()
    cl.editor.lista.selection_clear(0, 'end')
    cl.editor.lista.selection_set(len(cl.editor.pasos) - 1)
    for _ in range(3):
        cl.editor.mover(-1)
    cl.vista.set('tsne')
    cl.semilla.set(7)
    cl.sin_blancos.set(True)
    cl.amax.set('0.08')
    cl.usar_lof.set(True)
    cl.k_lof.set(4)
    app.analisis.clase_a.set('Enjuague')
    app.analisis.clase_b.set('Enjuague inoculado con ST')
    app.analisis.portaobjetos.set('MIRRIR')
    app.analisis.medio.set('BPW')
    antes_cl = cl.estado()
    antes_an = app.analisis.estado()
    antes_datos = {k: (v[0].copy(), v[1].copy()) for k, v in app.almacen.datos.items()}
    print(f'antes: {len(antes_datos)} espectros · cadena «{cl.editor.resumen()[:58]}…»')

    carpeta = Path(tempfile.mkdtemp(prefix='sesion_ftir_'))
    ruta = carpeta/'ftir_sesion.json'
    n = sesion.guardar(app, ruta)
    assert n == 16, f'guardó {n} espectros'
    print(f'guardada: {ruta.stat().st_size/1024:.0f} KB')

    # ---- la forma que espera el dashboard ----
    doc = json.loads(ruta.read_text(encoding='utf-8'))
    assert doc['kind'] == 'ftir-session' and doc['v'] == 1, 'cabecera distinta de la del dashboard'
    assert len(doc['axes']) == 1, f'{len(doc["axes"])} ejes para una sola planilla'
    assert len(doc['spectra']) == 16
    uno = doc['spectra'][0]
    for campo in ('archivo', 'hoja', 'axis', 'y'):
        assert campo in uno, f'al espectro le falta {campo}'
    assert isinstance(uno['y'], str), 'la absorbancia debería ir en base64'
    assert doc['cfg']['__blocks'][0]['type'] == 'vapor', 'la cadena no viajó en __blocks'
    assert doc['cfg']['method'] == 'tsne' and doc['cfg']['seed'] == 7
    print(f'formato: kind={doc["kind"]} v={doc["v"]} · {len(doc["axes"])} eje · '
          f'{len(doc["spectra"])} espectros · cfg con {len(doc["cfg"])} claves')

    # ---- ida y vuelta ----
    app.almacen.limpiar()
    cl.vista.set('pca')
    cl.semilla.set(0)
    cl.sin_blancos.set(False)
    cl.amax.set('')
    cl.usar_lof.set(False)
    cl.editor.preajuste.set(list(__import__('FTIR_Clusters.cadena', fromlist=['PREAJUSTES'])
                                 .PREAJUSTES)[0])
    cl.editor.cargar_preajuste()
    root.update()

    leidos, avisos = sesion.abrir(app, ruta)
    root.update()
    assert leidos == 16, f'leyó {leidos}'
    assert not avisos, f'avisos inesperados: {avisos}'
    assert len(app.almacen.datos) == 16

    for clave, (x0, y0) in antes_datos.items():
        assert clave in app.almacen.datos, f'se perdió {clave}'
        x1, y1 = app.almacen.datos[clave]
        assert np.array_equal(x0, x1) and np.array_equal(y0, y1), f'{clave} cambió al ir y volver'
    print('espectros idénticos bit a bit tras la ida y vuelta')

    despues_cl = cl.estado()
    for clave in ('method', 'seed', 'colorBy', '__blocks'):
        assert despues_cl[clave] == antes_cl[clave], f'no volvió {clave}: {despues_cl[clave]}'
    assert despues_cl['__app_clusters'] == antes_cl['__app_clusters'], 'no volvieron las opciones'
    assert app.analisis.estado() == antes_an, f'Análisis no volvió: {app.analisis.estado()}'
    print(f'configuración restaurada: vista {despues_cl["method"]}, semilla {despues_cl["seed"]}, '
          f'{len(despues_cl["__blocks"])} bloques, LOF '
          f'{despues_cl["__app_clusters"]["lof"]}, A máx {despues_cl["__app_clusters"]["amax"]}')

    # y que siga calculando con lo restaurado
    cl.vista.set('pca')
    cl.calcular()
    root.update_idletasks()
    assert cl.resultado is not None, 'no calcula tras abrir la sesión'
    print(f'calcula tras abrir: {cl.titulo.cget("text")[:60]}…')

    # ---- las fichas viajan: agrupar por tipo sigue funcionando sin inventario ----
    app.almacen.inv = {}
    app.almacen.avisar()
    root.update()
    claves, grupos = app.almacen.seleccion('tipo')
    assert len(set(grupos)) == 2, f'sin inventario los tipos se perdieron: {set(grupos)}'
    print(f'sin inventario a mano, los tipos siguen ahí: {sorted(set(grupos))}')

    # ---- ajustes del dashboard ----
    ajustes = None
    for base in (RAIZ.parent/'microorganismos-uai', RAIZ.parent.parent/'microorganismos-uai'):
        cands = sorted((base/'analisis_cadenas_por_escenario').glob('ftir_ajustes_*.json')) \
            if (base/'analisis_cadenas_por_escenario').is_dir() else []
        if cands:
            ajustes = cands[0]
            break
    if ajustes is None:
        print('ajustes del dashboard: no están en este computador, sin comprobar')
    else:
        leidos, avisos = sesion.abrir(app, ajustes)
        root.update()
        assert leidos == 0 and avisos, 'debería avisar de que son ajustes, no una sesión'
        assert len(app.almacen.datos) == 16, 'abrir ajustes no debe tocar los espectros'
        print(f'{ajustes.name}: cadena «{cl.editor.resumen()[:60]}…»; {avisos[0]}')

    # ---- un archivo que no es ni una cosa ni la otra ----
    malo = carpeta/'cualquiera.json'
    malo.write_text('{"hola": 1}', encoding='utf-8')
    try:
        sesion.abrir(app, malo)
    except ValueError as e:
        print(f'archivo ajeno: {e}')
    else:
        raise AssertionError('debería haberse negado a abrir un JSON cualquiera')

    root.destroy()
    for f in carpeta.glob('*'):
        f.unlink()
    carpeta.rmdir()
    print('OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
