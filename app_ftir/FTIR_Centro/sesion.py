"""Guardar y abrir sesiones en el mismo formato que el dashboard, para poder ir y volver.

El dashboard ya guarda sesiones así: {kind: 'ftir-session', v: 1, saved, axes, spectra, cfg}, con los
ejes y las absorbancias en base64 de Float64 little-endian, y los metadatos de cada espectro al lado.
La app escribe y lee exactamente eso, de modo que una sesión empezada en el navegador se abre aquí y
al revés. No se inventa un formato propio: un segundo formato obligaría a convertir a mano.

Lo que el dashboard no conoce de la app (la comparación de la pestaña Análisis) va en la clave __app
de cfg. El dashboard recorre cfg buscando controles por su id y lo que no reconoce lo ignora, así que
esa clave no le estorba. A la inversa, la app lee de cfg lo que entiende: __blocks es la cadena de
preprocesamiento, con los mismos bloques y los mismos nombres.
"""

import base64
from datetime import datetime
import json
from pathlib import Path
import struct
import tkinter as tk

import numpy as np

from FTIR_Datos import planillas


CLASE = 'ftir-session'
VERSION = 1


def _a_b64(vector):
    v = np.asarray(vector, dtype='<f8')
    return base64.b64encode(v.tobytes()).decode('ascii')


def _de_b64(texto):
    crudo = base64.b64decode(texto)
    if len(crudo) % 8:
        raise ValueError('un vector de la sesión está cortado')
    return np.frombuffer(crudo, dtype='<f8').copy()


def escribir(ruta, espectros, cfg):
    """espectros: lista de (ficha, x, y). Los ejes repetidos se guardan una sola vez, como el dashboard."""
    ejes = []
    indice = {}
    fuera = []
    for ficha, x, y in espectros:
        x = np.asarray(x, float)
        clave = (len(x), float(x[0]), float(x[-1]))
        if clave not in indice:
            indice[clave] = len(ejes)
            ejes.append(_a_b64(x))
        meta = {k: v for k, v in dict(ficha).items() if k not in ('x', 'y', 'axis')}
        meta['axis'] = indice[clave]
        meta['y'] = _a_b64(y)
        fuera.append(meta)
    documento = {'kind': CLASE, 'v': VERSION, 'saved': int(datetime.now().timestamp()*1000),
                 'axes': ejes, 'spectra': fuera, 'cfg': cfg}
    with open(ruta, 'w', encoding='utf-8') as f:
        json.dump(documento, f, ensure_ascii=False)
    return len(fuera)


def leer(ruta):
    """(lista de (ficha, x, y), cfg). Acepta también un ftir_ajustes_*.json: solo trae la cadena."""
    with open(ruta, encoding='utf-8') as f:
        documento = json.load(f)
    if not isinstance(documento, dict):
        raise ValueError('el archivo no tiene la forma de una sesión')
    if documento.get('kind') != CLASE:
        if '__blocks' in documento:                  # ajustes del dashboard: cadena, sin espectros
            return [], documento
        raise ValueError('no es un archivo de sesión ni de ajustes del dashboard')
    ejes = [_de_b64(e) for e in documento.get('axes', [])]
    espectros = []
    for s in documento.get('spectra', []):
        meta = dict(s)
        y = _de_b64(meta.pop('y'))
        i = int(meta.pop('axis', 0))
        if i >= len(ejes):
            raise ValueError('la sesión apunta a un eje que no trae')
        x = ejes[i]
        if len(x) != len(y):
            raise ValueError(f'«{meta.get("hoja", "?")}»: el eje tiene {len(x)} puntos y el espectro {len(y)}')
        espectros.append((meta, x, y))
    return espectros, documento.get('cfg') or {}


def guardar(app, ruta):
    """Todo lo abierto y cómo está configurada cada pestaña."""
    espectros = []
    for clave in sorted(app.almacen.datos):
        x, y = app.almacen.datos[clave]
        ficha = dict(app.almacen.ficha(clave))
        ficha.setdefault('archivo', clave[0])
        ficha.setdefault('hoja', clave[1])
        espectros.append((ficha, x, y))
    if not espectros:
        raise ValueError('no hay espectros abiertos que guardar')
    cfg = app.clusters.estado()
    cfg['__app'] = {'version': app.version, 'analisis': app.analisis.estado()}
    return escribir(ruta, espectros, cfg)


def abrir(app, ruta):
    """Devuelve un informe de lo que se restauró y de lo que no."""
    espectros, cfg = leer(ruta)
    avisos = []
    if espectros:
        app.almacen.limpiar()
        por_archivo = {}
        fichas = {}
        for ficha, x, y in espectros:
            archivo = (ficha.get('archivo') or 'sesión').strip() or 'sesión'
            hoja = (ficha.get('hoja') or f'espectro {len(fichas) + 1}').strip()
            por_archivo.setdefault(archivo, {})[hoja] = (np.asarray(x, float), np.asarray(y, float))
            fichas[(archivo, hoja)] = ficha
        app.almacen.poner_fichas(fichas)
        for archivo, hojas in por_archivo.items():
            app.almacen.poner(archivo, hojas)
    else:
        avisos.append('el archivo trae ajustes, no espectros: solo cargué la cadena')
    app.clusters.restaurar(cfg)
    propio = (cfg or {}).get('__app') or {}
    if propio.get('analisis'):
        app.analisis.restaurar(propio['analisis'])
    elif espectros:
        avisos.append('la sesión viene del dashboard: la pestaña Análisis queda como estaba')
    return len(espectros), avisos


# ---------- lo que se recupera solo al volver a abrir ----------

AUTO = 'ultima_sesion.json'


def guardar_auto(app, carpeta):
    """Las planillas abiertas y los ajustes, no los espectros.

    El dashboard guarda también los datos porque el navegador no puede volver a leer el archivo.
    Aquí las planillas siguen en su carpeta, así que basta con anotar cuáles estaban abiertas: el
    archivo pesa unos pocos kilobytes en vez de varios megas.
    """
    try:
        carpeta = Path(carpeta)
        carpeta.mkdir(parents=True, exist_ok=True)
        documento = {'kind': 'ftir-auto', 'v': 1,
                     'planillas': sorted({a for a, _h in app.almacen.datos}),
                     'pestana': app.tabs.index(app.tabs.select()),
                     'cfg': app.clusters.estado()}
        (carpeta/AUTO).write_text(json.dumps(documento, ensure_ascii=False), encoding='utf-8')
        return True
    except (OSError, ValueError, TypeError, tk.TclError):
        return False                      # que un fallo al guardar no impida cerrar la aplicación


def recuperar(app, carpeta):
    """Vuelve a abrir lo de la última vez. Devuelve (planillas abiertas, espectros, avisos)."""
    ruta = Path(carpeta)/AUTO
    if not ruta.exists():
        return 0, 0, []
    try:
        documento = json.loads(ruta.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return 0, 0, ['no se pudo leer la sesión anterior']
    if documento.get('kind') != 'ftir-auto':
        return 0, 0, []
    lista, _carpeta = planillas.listar()
    por_nombre = {p.nombre: p for p in lista}
    abiertas, espectros, avisos = 0, 0, []
    for nombre in documento.get('planillas') or []:
        p = por_nombre.get(nombre)
        if p is None:
            avisos.append(f'{nombre} ya no está en la carpeta')
            continue
        try:
            datos = planillas.abrir(p)
        except Exception as e:                        # planilla movida, en uso o estropeada
            avisos.append(f'{nombre}: {e}')
            continue
        app.almacen.poner(p.nombre, datos)
        abiertas += 1
        espectros += len(datos)
    if documento.get('cfg'):
        app.clusters.restaurar(documento['cfg'])
    try:
        app.tabs.select(int(documento.get('pestana', 0)))
    except (tk.TclError, TypeError, ValueError):
        pass
    return abiertas, espectros, avisos
