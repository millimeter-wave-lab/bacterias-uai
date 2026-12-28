"""Dibujo sobre un Canvas de Tkinter: marcas redondas, marco con rejilla y rótulos.

Lo justo para que los paneles no repitan la aritmética de los ejes. Devuelve las funciones que llevan
de unidades de los datos a píxeles, para que cada panel dibuje encima lo suyo.
"""

import math

import numpy as np

from FTIR_Tema import tema


MARGEN = (64, 16, 16, 44)       # izquierda, arriba, derecha, abajo


def marcas(lo, hi, n=6):
    """Hasta n+1 valores redondos dentro de [lo, hi]."""
    if not (hi > lo) or not all(map(math.isfinite, (lo, hi))):
        return []
    bruto = (hi - lo)/max(n, 1)
    escala = 10**math.floor(math.log10(bruto)) if bruto > 0 else 1
    for mult in (1, 2, 2.5, 5, 10):
        if bruto <= mult*escala:
            paso = mult*escala
            break
    else:
        paso = 10*escala
    v = math.ceil(lo/paso)*paso
    salida = []
    while v <= hi + paso*1e-9:
        salida.append(v)
        v += paso
    return salida


def num(v, decimales=2):
    """Un número como lo escribe el usuario: coma decimal. Las tablas y el gráfico, igual."""
    import math

    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return '—'
    return f'{v:.{decimales}f}'.replace('.', ',')


def _texto(v):
    a = abs(v)
    if a and (a < 0.01 or a >= 10000):
        return f'{v:.0e}'.replace('e-0', 'e-').replace('e+0', 'e')
    if a >= 100:
        return f'{v:,.0f}'.replace(',', '.')
    if a >= 1:
        return f'{v:.2f}'.replace('.', ',')
    return f'{v:.3f}'.replace('.', ',')


def ejes(lienzo, limites, titulo_x='', titulo_y='', invertir_x=False, nx=6, ny=5):
    """Marco, rejilla y rótulos. Devuelve (px, py, caja) o None si el lienzo aún no tiene tamaño."""
    c = tema.colores()
    ancho, alto = lienzo.winfo_width(), lienzo.winfo_height()
    if ancho < 80 or alto < 80:
        return None
    izq, arr, der, aba = MARGEN
    x0, y0, x1, y1 = izq, arr, ancho - der, alto - aba
    xmin, xmax, ymin, ymax = limites
    if not (xmax > xmin):
        xmax = xmin + 1e-9
    if not (ymax > ymin):
        ymax = ymin + 1e-9

    def px(v):
        t = (v - xmin)/(xmax - xmin)
        return x1 - t*(x1 - x0) if invertir_x else x0 + t*(x1 - x0)

    def py(v):
        return y1 - (v - ymin)/(ymax - ymin)*(y1 - y0)

    lienzo.create_rectangle(x0, y0, x1, y1, outline=c['linea'])
    for v in marcas(xmin, xmax, nx):
        x = px(v)
        lienzo.create_line(x, y0, x, y1, fill=c['rejilla'])
        lienzo.create_text(x, y1 + 6, text=_texto(v), anchor='n', fill=c['tenue'], font=(tema.FUENTE, 8))
    for v in marcas(ymin, ymax, ny):
        y = py(v)
        lienzo.create_line(x0, y, x1, y, fill=c['rejilla'])
        lienzo.create_text(x0 - 6, y, text=_texto(v), anchor='e', fill=c['tenue'], font=(tema.FUENTE, 8))
    if titulo_x:
        lienzo.create_text((x0 + x1)/2, alto - 12, text=titulo_x, fill=c['tenue'], font=(tema.FUENTE, 9))
    if titulo_y:
        lienzo.create_text(13, (y0 + y1)/2, text=titulo_y, angle=90, fill=c['tenue'], font=(tema.FUENTE, 9))
    return px, py, (x0, y0, x1, y1)


def vacio(lienzo, mensaje):
    c = tema.colores()
    lienzo.delete('all')
    ancho, alto = lienzo.winfo_width(), lienzo.winfo_height()
    if ancho > 20 and alto > 20:
        lienzo.create_text(ancho/2, alto/2, text=mensaje, fill=c['tenue'], width=ancho - 40, justify='center')


def leyenda(lienzo, caja, entradas, filas_max=3):
    """Cuadritos de color con su etiqueta, juntos arriba a la izquierda del marco.

    Van seguidos y saltan de línea cuando no caben: repartirlos por todo el ancho los aleja tanto que
    cuesta leerlos como una sola leyenda.
    """
    import tkinter.font as tkfont

    c = tema.colores()
    x0, y0, x1, _y1 = caja
    try:
        medir = tkfont.Font(font=(tema.FUENTE, 8)).measure
    except Exception:                                  # sin ventana todavía: ancho aproximado
        def medir(s):
            return 6*len(s)
    cx, cy = x0 + 8, y0 + 12
    # Un fondo detrás: la leyenda cae sobre las curvas o las barras y sin él se confunde con ellas.
    ancho_total = sum(14 + medir(e) + 16 for e, _c in entradas)
    filas = min(filas_max, 1 + int(ancho_total//max(1, x1 - x0 - 12)))
    lienzo.create_rectangle(x0 + 2, y0 + 3, x1 - 2, y0 + 5 + 16*filas,
                            fill=c['superficie'], outline=c['linea'], width=1)
    for i, (etiqueta, color) in enumerate(entradas):
        ancho = 14 + medir(etiqueta) + 16
        if cx + ancho > x1 - 4 and cx > x0 + 8:        # no cabe: línea siguiente
            cx, cy = x0 + 8, cy + 16
            if cy > y0 + 12 + 16*(filas_max - 1):
                lienzo.create_text(cx, cy, text=f'… y {len(entradas) - i} más', anchor='w',
                                   fill=c['tenue'], font=(tema.FUENTE, 8))
                return
        lienzo.create_rectangle(cx, cy - 4, cx + 9, cy + 5, fill=color, outline='')
        lienzo.create_text(cx + 14, cy, text=etiqueta, anchor='w', fill=c['tinta'], font=(tema.FUENTE, 8))
        cx += ancho


def recortar(vertices, caja):
    """Recorta un polígono al marco (Sutherland–Hodgman), para que no se salga del gráfico.

    Tkinter dibuja fuera del área del gráfico si se le deja, y una elipse ancha acaba invadiendo los
    rótulos y el resto del panel.
    """
    x0, y0, x1, y1 = caja
    bordes = (('x', x0, 1), ('x', x1, -1), ('y', y0, 1), ('y', y1, -1))
    puntos = list(vertices)
    for eje, valor, signo in bordes:
        if not puntos:
            return []
        def dentro(p):
            return signo*((p[0] if eje == 'x' else p[1]) - valor) >= 0
        salida = []
        for i, actual in enumerate(puntos):
            previo = puntos[i - 1]
            if dentro(actual):
                if not dentro(previo):
                    salida.append(_corte(previo, actual, eje, valor))
                salida.append(actual)
            elif dentro(previo):
                salida.append(_corte(previo, actual, eje, valor))
        puntos = salida
    return puntos


def _corte(a, b, eje, valor):
    i = 0 if eje == 'x' else 1
    d = b[i] - a[i]
    t = 0.0 if d == 0 else (valor - a[i])/d
    return (a[0] + t*(b[0] - a[0]), a[1] + t*(b[1] - a[1]))


# ---------- tres dimensiones ----------

ANGULO_INICIAL = (-60.0, 20.0)       # azimut, elevación: la vista de tres cuartos de siempre
_SILUETA = (0.5, 0.5, 0.5)           # medio lado del cubo en cada eje, para medir cuánto ocupa girado


def _rotacion(azimut, elevacion):
    """Los senos y cosenos una vez, no tres por punto."""
    a, e = math.radians(azimut), math.radians(elevacion)
    return math.cos(a), math.sin(a), math.cos(e), math.sin(e)


def proyectar3d(puntos, limites, angulos, caja, zoom=1.0):
    """Puntos (n,3) a píxeles, sin perspectiva. Devuelve (xy, profundidad).

    Es una proyección ortográfica: las distancias no se encogen con la lejanía. En perspectiva, dos
    puntos igual de separados se verían distintos según dónde caigan, y aquí la distancia es lo que
    se está leyendo. La sensación de volumen la da el tamaño del punto, no la deformación del espacio.
    """
    p = np.asarray(puntos, float).reshape(-1, 3)
    centro = np.array([[(limites[2*i] + limites[2*i + 1])/2 for i in range(3)]])
    escala = np.array([[max(limites[2*i + 1] - limites[2*i], 1e-12) for i in range(3)]])
    u = (p - centro)/escala                                   # cubo de lado 1 centrado en el origen
    ca, sa, ce, se = _rotacion(*angulos)
    x1 = u[:, 0]*ca - u[:, 1]*sa
    y1 = u[:, 0]*sa + u[:, 1]*ca
    horizontal = x1
    vertical = u[:, 2]*ce - y1*se
    profundidad = y1*ce + u[:, 2]*se
    x0, y0, x1c, y1c = caja
    # El cubo se mide girado como está ahora y se escala para llenar el hueco. Con un factor fijo
    # para el peor giro posible, la caja se queda pequeña en las vistas normales y sobra lienzo.
    ancho_u = max(abs(_SILUETA[0]*ca) + abs(_SILUETA[1]*sa), 1e-9)
    alto_u = max(abs(_SILUETA[2]*ce) + (abs(_SILUETA[0]*sa) + abs(_SILUETA[1]*ca))*abs(se), 1e-9)
    lado = min((x1c - x0)/(2*ancho_u), (y1c - y0)/(2*alto_u))*0.98*zoom
    cx, cy = (x0 + x1c)/2, (y0 + y1c)/2
    return np.column_stack([cx + horizontal*lado, cy - vertical*lado]), profundidad


def ejes3d(lienzo, limites, angulos, titulos, zoom=1.0):
    """Caja de alambre con rótulos. Devuelve (proyectar, caja) o None si el lienzo no tiene tamaño.

    Las aristas del fondo van en el color de la rejilla y las del frente en el de la línea: sin esa
    diferencia la caja se lee como un hexágono plano y el volumen desaparece.
    """
    c = tema.colores()
    ancho, alto = lienzo.winfo_width(), lienzo.winfo_height()
    if ancho < 80 or alto < 80:
        return None
    caja = (46, 26, ancho - 46, alto - 30)   # hueco para los rótulos de los tres ejes

    def proyectar(puntos):
        return proyectar3d(puntos, limites, angulos, caja, zoom)

    vx = (limites[0], limites[1])
    vy = (limites[2], limites[3])
    vz = (limites[4], limites[5])
    esquinas = np.array([[vx[i], vy[j], vz[k]] for i in (0, 1) for j in (0, 1) for k in (0, 1)])
    pe, prof = proyectar(esquinas)
    aristas = [(0, 1), (0, 2), (0, 4), (1, 3), (1, 5), (2, 3), (2, 6), (3, 7),
               (4, 5), (4, 6), (5, 7), (6, 7)]
    orden = sorted(aristas, key=lambda ar: prof[ar[0]] + prof[ar[1]])
    for a, b in orden:
        atras = (prof[a] + prof[b])/2 < 0
        # Las del fondo, discontinuas pero no más claras que la rejilla: si casi no se ven, la caja
        # se lee abierta y un punto alto parece estar flotando fuera de ella.
        lienzo.create_line(*pe[a], *pe[b], fill=c['tenue'] if atras else c['linea'],
                           dash=(2, 4) if atras else None)
    # Cada eje se rotula en su arista más al borde del dibujo: la más cercana al lector puede caer
    # en mitad de la caja, y entonces el nombre se lee encima de los puntos.
    ejes_aristas = {0: [(0, 4), (1, 5), (2, 6), (3, 7)],      # varía x
                    1: [(0, 2), (1, 3), (4, 6), (5, 7)],      # varía y
                    2: [(0, 1), (2, 3), (4, 5), (6, 7)]}      # varía z
    centro = pe.mean(axis=0)

    def lejos(par):
        medio = (pe[par[0]] + pe[par[1]])/2
        return math.hypot(*(medio - centro))

    for eje, lista in ejes_aristas.items():
        a, b = max(lista, key=lejos)
        medio = (pe[a] + pe[b])/2
        fuera = medio - centro
        norma = math.hypot(*fuera) or 1.0
        unidad = fuera/norma
        # Nombre y rango en un solo rótulo: con un número en cada esquina, los de ejes vecinos se
        # escriben uno encima de otro, porque comparten esquina.
        lo, hi = limites[2*eje], limites[2*eje + 1]
        lienzo.create_text(*(medio + unidad*24), text=titulos[eje], fill=c['tenue'],
                           font=(tema.FUENTE, 8))
        lienzo.create_text(*(medio + unidad*24 + np.array([0.0, 11.0])),
                           text=f'{_texto(lo)} a {_texto(hi)}', fill=c['tenue'], font=(tema.FUENTE, 7))
    return proyectar, caja
