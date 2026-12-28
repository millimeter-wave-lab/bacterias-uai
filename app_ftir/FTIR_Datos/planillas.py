"""Lectura de las planillas JASCO y el inventario que las describe. Solo lectura: nunca escribe en un .xlsx.

Cada hoja de un .xlsx es un espectro: 20 filas de encabezado, la marca XYDATA, los pares x,y y un pie
«Extended Information». La lectura es la misma que usa construir_cache.py en el repositorio del proyecto.
"""

import csv
from dataclasses import dataclass, field
import os
from pathlib import Path

import numpy as np
import openpyxl


EJE_N = 1869            # puntos del eje común a todas las planillas del proyecto
EJE_TOL = 2e-4
# El principal manda. Las planillas posteriores llevan inventario aparte, porque el caché del proyecto indexa por
# posición sobre las 612 filas del principal y añadirle filas lo rompería.
INVENTARIOS = ('inventario_espectros_FTIR.csv', 'inventario_espectros_2212.csv')


def carpeta_datos():
    """Dónde están las planillas: FTIR_DATOS, la carpeta datos/ junto a la app, o la del repositorio."""
    if os.getenv('FTIR_DATOS'):
        return Path(os.environ['FTIR_DATOS'])
    propia = Path(__file__).resolve().parent.parent/'datos'
    if propia.is_dir() and any(propia.glob('*.xlsx')):
        return propia
    return Path(__file__).resolve().parents[2]/'ftir_jasco'/'data'


def carpeta_inventario():
    base = Path(__file__).resolve().parents[2]
    propio = Path(__file__).resolve().parent.parent/'datos'
    return propio if (propio/'inventario_espectros_FTIR.csv').is_file() else base/'microorganismos-uai'/'inventario_datos'


def num(v):
    """1811 guarda los números como texto con coma decimal."""
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).strip().replace(',', '.'))
    except (ValueError, AttributeError):
        return None


def leer_hoja(ws):
    """(x, y) en orden ascendente de número de onda, o None si la hoja no trae datos."""
    pares, dentro = [], False
    for r in ws.iter_rows(values_only=True, max_col=2):
        if len(r) < 2:
            continue
        if isinstance(r[0], str) and r[0].strip() == 'XYDATA':
            dentro = True
            continue
        if not dentro:
            continue
        a, b = num(r[0]), num(r[1])
        if a is None or b is None:
            if pares:
                break
            continue
        pares.append((a, b))
    if not pares:
        return None
    p = np.array(sorted(pares))
    return p[:, 0], p[:, 1]


@dataclass
class Planilla:
    ruta: Path
    hojas: list = field(default_factory=list)      # nombres de las hojas con datos
    vacias: int = 0
    aviso: str = ''

    @property
    def nombre(self):
        return self.ruta.stem

    @property
    def n(self):
        return len(self.hojas)


def listar(carpeta=None):
    """Las planillas de la carpeta, ordenadas por nombre. No abre los archivos."""
    carpeta = Path(carpeta) if carpeta else carpeta_datos()
    if not carpeta.is_dir():
        return [], carpeta
    return [Planilla(p) for p in sorted(carpeta.glob('*.xlsx')) if not p.name.startswith('~$')], carpeta


def abrir(planilla):
    """Rellena hojas y vacias, y devuelve {hoja: (x, y)}. Avisa si alguna hoja usa otro eje."""
    espectros, ejes = {}, []
    wb = openpyxl.load_workbook(planilla.ruta, read_only=True, data_only=True)
    try:
        for ws in wb.worksheets:
            r = leer_hoja(ws)
            if r is None:
                planilla.vacias += 1
                continue
            espectros[ws.title.strip()] = r
            ejes.append(len(r[0]))
    finally:
        wb.close()
    planilla.hojas = list(espectros)
    distintos = sorted(set(ejes))
    if distintos and distintos != [EJE_N]:
        planilla.aviso = f'eje distinto del habitual: {", ".join(str(d) for d in distintos)} puntos'
    return espectros


def mismo_eje(espectros):
    """True si todas las hojas comparten el eje, dentro de la tolerancia."""
    ejes = [x for x, _ in espectros.values()]
    if not ejes:
        return True
    return all(len(e) == len(ejes[0]) and np.allclose(e, ejes[0], atol=EJE_TOL, rtol=0) for e in ejes)


def inventario():
    """{(archivo, hoja): fila} de los inventarios del proyecto, o {} si no están a mano."""
    filas = {}
    for nombre in INVENTARIOS:
        ruta = carpeta_inventario()/nombre
        if not ruta.is_file():
            continue
        with ruta.open(encoding='utf-8', newline='') as f:
            for fila in csv.DictReader(f):
                filas[(fila['archivo'], fila['hoja'])] = fila
    return filas


def metadatos(inv, archivo, hoja):
    """La fila del inventario para una hoja. El inventario llama «0810_» a 0810.xlsx."""
    for clave in ((archivo, hoja), (archivo + '_', hoja), (archivo.rstrip('_'), hoja)):
        if clave in inv:
            return inv[clave]
    return None
