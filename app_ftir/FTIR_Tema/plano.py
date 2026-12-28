"""Un gráfico de dispersión que se puede manejar: mover, acercar, seleccionar, girar en 3D.

El dashboard usa Plotly, que trae esto hecho. Aquí hay que dibujarlo sobre un Canvas de Tkinter, así
que todo vive en un solo sitio: el panel le entrega los puntos y sus grupos, y este módulo se ocupa
de la vista (zoom y desplazamiento), de las herramientas del cursor, de la leyenda, de los nombres y
de devolver qué puntos quedaron seleccionados.

Tkinter no tiene transparencia: la opacidad de los puntos y el relleno de las elipses se consiguen
mezclando el color con el del fondo. Se ve igual mientras nada se superponga de verdad.
"""

import tkinter as tk
from tkinter import ttk

import numpy as np

from FTIR_Tema import grafico, tema


HERRAMIENTAS = (('mano', 'Mover'), ('zoom', 'Zoom'), ('lazo', 'Lazo'), ('caja', 'Caja'))
SIMBOLOS = ('circulo', 'cuadrado', 'triangulo', 'rombo', 'equis', 'cruz')


def mezclar(color, fondo, alfa):
    """Un color con `alfa` de opacidad sobre `fondo`, ya que el Canvas no sabe de transparencia."""
    alfa = max(0.0, min(1.0, float(alfa)))

    def partes(h):
        h = h.lstrip('#')
        if len(h) == 3:
            h = ''.join(ch*2 for ch in h)
        return [int(h[i:i + 2], 16) for i in (0, 2, 4)]

    a, b = partes(color), partes(fondo)
    return '#%02x%02x%02x' % tuple(int(round(ai*alfa + bi*(1 - alfa))) for ai, bi in zip(a, b))


def dentro_de(poligono, punto):
    """Punto en polígono por conteo de cruces; es lo que decide a quién atrapa el lazo."""
    x, y = punto
    dentro = False
    n = len(poligono)
    for i in range(n):
        x0, y0 = poligono[i]
        x1, y1 = poligono[i - 1]
        if (y0 > y) != (y1 > y):
            corte = x0 + (y - y0)*(x1 - x0)/((y1 - y0) or 1e-12)
            if x < corte:
                dentro = not dentro
    return dentro


def elipse_cubriendo(puntos, modo='c95', n=72):
    """Contorno de un grupo en coordenadas de los datos, o None con menos de tres puntos.

    `c68` y `c95` son los contornos de una normal bivariada (radio de Mahalanobis χ² con 2 grados de
    libertad). `todos` agranda ese mismo contorno hasta tocar el punto más alejado del grupo, así que
    no deja ninguno fuera; no es la elipse mínima de verdad, y por eso puede quedar algo holgada.
    """
    P = np.asarray(puntos, float)
    if len(P) < 3:
        return None
    centro = P.mean(0)
    cov = np.cov((P - centro).T)
    if not np.all(np.isfinite(cov)):
        return None
    valores, vectores = np.linalg.eigh(cov)
    valores = np.clip(valores, 1e-18, None)
    radio = {'c68': 1.5151, 'c95': 2.4477}.get(modo, 2.4477)   # sqrt(chi2.ppf(p, 2))
    if modo == 'todos':
        blanqueado = (P - centro) @ vectores / np.sqrt(valores)
        radio = float(np.sqrt((blanqueado**2).sum(1)).max())*1.02 or 1.0
    t = np.linspace(0, 2*np.pi, n, endpoint=False)
    circulo = np.vstack([np.cos(t), np.sin(t)])
    return (vectores @ (np.sqrt(valores)[:, None]*radio*circulo)).T + centro


class Plano:
    """El gráfico y su barra de herramientas. `marco` es lo que el panel coloca en su rejilla."""

    def __init__(self, parent, al_seleccionar=None, al_cambiar_vista=None, alto=280):
        self.al_seleccionar = al_seleccionar
        self.al_cambiar_vista = al_cambiar_vista
        self.marco = ttk.Frame(parent)
        self.marco.columnconfigure(0, weight=1)
        self.marco.rowconfigure(1, weight=1)

        barra = ttk.Frame(self.marco)
        barra.grid(row=0, column=0, sticky='ew', pady=(0, 4))
        self.herramienta = tk.StringVar(value='mano')
        ttk.Label(barra, text='Cursor', style='Sub.TLabel').pack(side='left', padx=(0, 4))
        self.combo = ttk.Combobox(barra, state='readonly', width=8,
                                  values=[nombre for _c, nombre in HERRAMIENTAS])
        self.combo.set('Mover')
        self.combo.pack(side='left')
        self.combo.bind('<<ComboboxSelected>>', self._cambiar_herramienta)
        for texto, ayuda, orden in (('−', 'Alejar', self.alejar), ('＋', 'Acercar', self.acercar),
                                    ('⤢', 'Ajustar a los puntos', self.autoescala),
                                    ('⌂', 'Vista inicial', self.inicio)):
            b = ttk.Button(barra, text=texto, width=3, command=orden)
            b.pack(side='left', padx=(4, 0))
            _ayuda(b, ayuda)
        self.nombres = tk.BooleanVar(value=False)
        ttk.Checkbutton(barra, text='Nombres', variable=self.nombres,
                        command=self.dibujar).pack(side='left', padx=(10, 0))
        b = ttk.Button(barra, text='⤓', width=3, command=self.guardar_imagen)
        b.pack(side='left', padx=(6, 0))
        _ayuda(b, 'Guardar la figura (SVG)')
        self.info = ttk.Label(barra, text='', style='Sub.TLabel')
        self.info.pack(side='left', padx=(10, 0))

        self.lienzo = tk.Canvas(self.marco, highlightthickness=1, height=alto,
                                 background=tema.colores()['superficie'])
        self.lienzo.grid(row=1, column=0, sticky='nsew')

        # datos
        self.puntos = None
        self.grupos = []
        self.etiquetas = []
        self.marcados = set()
        self.colores = {}
        self.simbolos = []                      # símbolo de cada punto, cuando se pide «forma por»
        self.formas = []                        # (valor, símbolo) para la segunda leyenda
        self.titulos = ('', '')
        self.seleccion = set()
        self.ocultos = set()

        # estilo, que el panel cambia desde sus controles
        self.tam_punto = 8
        self.opacidad = 0.85
        self.con_elipses = False
        self.modo_elipse = 'c95'
        self.relleno = 0.14

        # vista
        self.vista = None                       # (x0, x1, y0, y1) o None = ajustada a los puntos
        self.angulos = list(grafico.ANGULO_INICIAL)
        self.zoom3d = 1.0
        self._arrastre = None
        self._xy = None                         # píxeles de cada punto, para el cursor y la selección
        self._cajas_leyenda = []
        self._caja = None

        self.lienzo.bind('<Configure>', lambda _e: self.dibujar())
        self.lienzo.bind('<ButtonPress-1>', self._pulsar)
        self.lienzo.bind('<B1-Motion>', self._arrastrar)
        self.lienzo.bind('<ButtonRelease-1>', self._soltar)
        self.lienzo.bind('<Double-Button-1>', lambda _e: self.inicio())
        self.lienzo.bind('<MouseWheel>', self._rueda)
        self.lienzo.bind('<Motion>', self._mover_cursor)
        self.lienzo.bind('<Leave>', lambda _e: self.lienzo.delete('rotulo'))
        tema.observar(lambda _c: self.dibujar())

    def guardar_imagen(self):
        """La figura tal cual está, en SVG: se abre en el navegador y se pega en un documento."""
        from tkinter import filedialog, messagebox

        from FTIR_Tema import exportar

        if self.puntos is None:
            messagebox.showinfo('Guardar la figura', 'Calcula antes: el gráfico está vacío.')
            return
        ruta = filedialog.asksaveasfilename(title='Guardar la figura', defaultextension='.svg',
                                            initialfile='ftir_grafico.svg',
                                            filetypes=[('SVG', '*.svg')])
        if not ruta:
            return
        n = exportar.a_svg(self.lienzo, ruta, fondo=tema.colores()['superficie'])
        messagebox.showinfo('Guardar la figura', f'{n} elementos guardados en\n{ruta}')

    # ---------- datos ----------

    def poner(self, puntos, grupos, etiquetas, colores, titulos, marcados=(), simbolos=None,
              formas=()):
        nuevo = puntos is None or self.puntos is None or len(puntos) != len(self.puntos)
        self.puntos = None if puntos is None else np.asarray(puntos, float)
        self.grupos = list(grupos)
        self.etiquetas = list(etiquetas)
        self.colores = dict(colores)
        self.simbolos = list(simbolos or [])
        self.formas = list(formas)
        self.titulos = tuple(titulos)
        self.marcados = set(marcados)
        if nuevo:
            self.vista = None
            self.seleccion = set()
            self.ocultos = set()

    def vaciar(self, mensaje='Elige la cadena y pulsa Calcular'):
        self.puntos = None
        self._xy = None
        self.seleccion = set()
        grafico.vacio(self.lienzo, mensaje)
        self._texto_info()

    def visibles(self):
        """Índices que se dibujan: todos menos los de un grupo apagado en la leyenda."""
        if self.puntos is None:
            return []
        return [i for i, g in enumerate(self.grupos) if g not in self.ocultos]

    # ---------- vista ----------

    def _limites_datos(self):
        idx = self.visibles() or list(range(len(self.puntos)))
        P = self.puntos[idx]
        bordes = [P]
        if self.con_elipses and P.shape[1] == 2:
            # Las elipses entran en la cuenta: si no, una nube ancha deja su elipse cortada por el marco.
            for g in sorted(set(self.grupos) - self.ocultos):
                contorno = elipse_cubriendo(self.puntos[[i for i in idx if self.grupos[i] == g]],
                                            self.modo_elipse)
                if contorno is not None:
                    bordes.append(contorno)
        todo = np.vstack(bordes)
        limites = []
        for eje in range(P.shape[1]):
            lo, hi = float(todo[:, eje].min()), float(todo[:, eje].max())
            pad = (hi - lo)*0.06 or (abs(lo)*0.08 or 1.0)
            limites += [lo - pad, hi + pad]
        return limites

    def _limites(self):
        if self.vista is not None:
            return list(self.vista)
        return self._limites_datos()[:4]

    def en_3d(self):
        return self.puntos is not None and self.puntos.shape[1] == 3

    def autoescala(self):
        """Ajusta la vista a los puntos que se están dibujando."""
        self.vista = None
        if self.en_3d():
            self.zoom3d = 1.0
        self.dibujar()
        self._avisar_vista()

    def inicio(self):
        """Todo como recién calculado: vista completa, ángulos de origen y nada seleccionado."""
        self.vista = None
        self.angulos = list(grafico.ANGULO_INICIAL)
        self.zoom3d = 1.0
        self.ocultos = set()
        self.dibujar()
        self._avisar_vista()

    def _escalar(self, factor, centro=None):
        if self.en_3d():
            self.zoom3d = max(0.3, min(4.0, self.zoom3d/factor))
            self.dibujar()
            return
        x0, x1, y0, y1 = self._limites()
        cx, cy = centro or ((x0 + x1)/2, (y0 + y1)/2)
        self.vista = (cx + (x0 - cx)*factor, cx + (x1 - cx)*factor,
                      cy + (y0 - cy)*factor, cy + (y1 - cy)*factor)
        self.dibujar()
        self._avisar_vista()

    def acercar(self):
        self._escalar(1/1.3)

    def alejar(self):
        self._escalar(1.3)

    def _avisar_vista(self):
        if self.al_cambiar_vista:
            self.al_cambiar_vista()

    # ---------- herramientas ----------

    def _cambiar_herramienta(self, _evento=None):
        nombre = self.combo.get()
        for clave, texto in HERRAMIENTAS:
            if texto == nombre:
                self.herramienta.set(clave)
        self._texto_info()

    def _a_datos(self, x, y):
        """De píxeles a unidades de los datos; solo tiene sentido en 2D."""
        if not self._caja:
            return None
        x0p, y0p, x1p, y1p = self._caja
        xmin, xmax, ymin, ymax = self._limites()
        tx = (x - x0p)/max(x1p - x0p, 1e-9)
        ty = (y1p - y)/max(y1p - y0p, 1e-9)
        return xmin + tx*(xmax - xmin), ymin + ty*(ymax - ymin)

    def _pulsar(self, evento):
        if self.puntos is None:
            return
        for (x0, y0, x1, y1), grupo in self._cajas_leyenda:
            if x0 <= evento.x <= x1 and y0 <= evento.y <= y1:
                self.ocultos ^= {grupo}
                self.vista = None
                self.dibujar()
                return
        if self.en_3d():
            self._arrastre = ('girar', evento.x, evento.y, self.angulos[0], self.angulos[1])
            return
        herramienta = self.herramienta.get()
        if herramienta == 'mano':
            self._arrastre = ('mover', evento.x, evento.y, self._limites())
        elif herramienta == 'lazo':
            self._arrastre = ('lazo', [(evento.x, evento.y)])
        else:
            self._arrastre = (herramienta, evento.x, evento.y, evento.x, evento.y)

    def _arrastrar(self, evento):
        if not self._arrastre:
            return
        modo = self._arrastre[0]
        if modo == 'girar':
            _m, x0, y0, az0, el0 = self._arrastre
            self.angulos[0] = (az0 + (evento.x - x0)*0.5) % 360
            self.angulos[1] = max(-89.0, min(89.0, el0 - (evento.y - y0)*0.5))
            self.dibujar()
        elif modo == 'mover':
            _m, x0, y0, limites = self._arrastre
            if not self._caja:
                return
            px0, py0, px1, py1 = self._caja
            xmin, xmax, ymin, ymax = limites
            dx = (evento.x - x0)/max(px1 - px0, 1e-9)*(xmax - xmin)
            dy = (evento.y - y0)/max(py1 - py0, 1e-9)*(ymax - ymin)
            self.vista = (xmin - dx, xmax - dx, ymin + dy, ymax + dy)
            self.dibujar()
        elif modo == 'lazo':
            self._arrastre[1].append((evento.x, evento.y))
            self.lienzo.delete('goma')
            if len(self._arrastre[1]) > 1:
                self.lienzo.create_line(*[v for p in self._arrastre[1] for v in p],
                                        fill=tema.colores()['acento'], tags='goma')
        else:
            self._arrastre = (modo, self._arrastre[1], self._arrastre[2], evento.x, evento.y)
            self.lienzo.delete('goma')
            self.lienzo.create_rectangle(self._arrastre[1], self._arrastre[2], evento.x, evento.y,
                                         outline=tema.colores()['acento'], dash=(3, 3), tags='goma')

    def _soltar(self, evento):
        arrastre, self._arrastre = self._arrastre, None
        self.lienzo.delete('goma')
        if not arrastre or self.puntos is None:
            return
        modo = arrastre[0]
        if modo in ('girar', 'mover'):
            self._avisar_vista()
            return
        if modo == 'lazo':
            camino = arrastre[1]
            if len(camino) < 3:
                return
            self._elegir([i for i in self.visibles() if dentro_de(camino, tuple(self._xy[i]))])
            return
        _m, x0, y0, x1, y1 = arrastre
        if abs(x1 - x0) < 4 or abs(y1 - y0) < 4:
            return
        caja = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        if modo == 'zoom':
            a, b = self._a_datos(caja[0], caja[3]), self._a_datos(caja[2], caja[1])
            if a and b:
                self.vista = (a[0], b[0], a[1], b[1])
                self.dibujar()
                self._avisar_vista()
            return
        self._elegir([i for i in self.visibles()
                      if caja[0] <= self._xy[i][0] <= caja[2] and caja[1] <= self._xy[i][1] <= caja[3]])

    def _elegir(self, indices):
        self.seleccion = set(indices)
        self.dibujar()
        if self.al_seleccionar:
            self.al_seleccionar(sorted(self.seleccion))

    def quitar_seleccion(self):
        self._elegir([])

    def _rueda(self, evento):
        if self.puntos is None:
            return
        factor = 1/1.1 if evento.delta > 0 else 1.1
        self._escalar(factor, None if self.en_3d() else self._a_datos(evento.x, evento.y))

    def _mover_cursor(self, evento):
        """El nombre del espectro bajo el cursor, que es lo que en el dashboard da Plotly al pasar."""
        self.lienzo.delete('rotulo')
        if self._xy is None or self.puntos is None:
            return
        visibles = self.visibles()
        if not visibles:
            return
        d = np.hypot(self._xy[visibles, 0] - evento.x, self._xy[visibles, 1] - evento.y)
        i = visibles[int(np.argmin(d))]
        if d.min() > 9:
            return
        c = tema.colores()
        texto = f'{self.etiquetas[i]}\n{self.grupos[i]}'
        t = self.lienzo.create_text(evento.x + 12, evento.y - 10, text=texto, anchor='nw',
                                    fill=c['tinta'], font=(tema.FUENTE, 8), tags='rotulo')
        x0, y0, x1, y1 = self.lienzo.bbox(t)
        ancho = self.lienzo.winfo_width()
        if x1 > ancho - 4:                       # cerca del borde derecho, el rótulo va a la izquierda
            self.lienzo.move(t, -(x1 - ancho + 8) - 24, 0)
            x0, y0, x1, y1 = self.lienzo.bbox(t)
        f = self.lienzo.create_rectangle(x0 - 4, y0 - 3, x1 + 4, y1 + 3, fill=c['superficie'],
                                         outline=c['linea'], tags='rotulo')
        self.lienzo.tag_raise(t, f)

    # ---------- dibujo ----------

    def dibujar(self):
        if self.puntos is None:
            self.vaciar()
            return
        c = tema.colores()
        self.lienzo.delete('all')
        self._cajas_leyenda = []
        if self.en_3d():
            caja = self._dibujar3d(c)
        else:
            caja = self._dibujar2d(c)
        if caja is None:
            return
        self._caja = caja
        self._leyenda(caja, c)
        self._texto_info()

    def _marca(self, x, y, radio, color, simbolo, relleno=True):
        borde = '' if relleno else color
        fondo = color if relleno else ''
        if simbolo == 'cuadrado':
            self.lienzo.create_rectangle(x - radio, y - radio, x + radio, y + radio,
                                         fill=fondo, outline=borde, width=2 if borde else 1)
        elif simbolo == 'triangulo':
            self.lienzo.create_polygon(x, y - radio*1.2, x - radio, y + radio*0.8, x + radio,
                                       y + radio*0.8, fill=fondo, outline=borde or color,
                                       width=2 if borde else 1)
        elif simbolo == 'rombo':
            self.lienzo.create_polygon(x, y - radio*1.2, x - radio*1.2, y, x, y + radio*1.2,
                                       x + radio*1.2, y, fill=fondo, outline=borde or color,
                                       width=2 if borde else 1)
        elif simbolo in ('equis', 'cruz'):
            d = radio*1.1
            pares = (((-d, -d), (d, d)), ((-d, d), (d, -d))) if simbolo == 'equis' else \
                    (((0, -d), (0, d)), ((-d, 0), (d, 0)))
            for (ax, ay), (bx, by) in pares:
                self.lienzo.create_line(x + ax, y + ay, x + bx, y + by, fill=color, width=2)
        else:
            self.lienzo.create_oval(x - radio, y - radio, x + radio, y + radio,
                                    fill=fondo, outline=borde, width=2 if borde else 1)

    def _dibujar2d(self, c):
        xmin, xmax, ymin, ymax = self._limites()
        ejes = grafico.ejes(self.lienzo, (xmin, xmax, ymin, ymax),
                            titulo_x=self.titulos[0], titulo_y=self.titulos[1])
        if ejes is None:
            return None
        px, py, caja = ejes
        visibles = self.visibles()
        self._xy = np.zeros((len(self.puntos), 2))
        for i in range(len(self.puntos)):
            self._xy[i] = (px(self.puntos[i, 0]), py(self.puntos[i, 1]))

        if self.con_elipses:
            for g in sorted(set(self.grupos) - self.ocultos):
                idx = [i for i in visibles if self.grupos[i] == g]
                contorno = elipse_cubriendo(self.puntos[idx], self.modo_elipse)
                if contorno is None:
                    continue
                vertices = grafico.recortar([(px(vx), py(vy)) for vx, vy in contorno], caja)
                if len(vertices) < 3:
                    continue
                planos = [v for punto in vertices for v in punto]
                color = self.colores.get(g, c['acento'])
                self.lienzo.create_polygon(*planos, fill=mezclar(color, c['superficie'], self.relleno),
                                           outline=color, width=1)

        radio = max(2.0, self.tam_punto/2)
        for i in visibles:
            x, y = self._xy[i]
            if not (caja[0] - radio <= x <= caja[2] + radio and caja[1] - radio <= y <= caja[3] + radio):
                continue                        # fuera del marco por el zoom: no se dibuja
            color = self.colores.get(self.grupos[i], c['acento'])
            if i in self.seleccion:
                self.lienzo.create_oval(x - radio - 4, y - radio - 4, x + radio + 4, y + radio + 4,
                                        outline=c['acento'], width=2)
            marcado = self.etiquetas[i] in self.marcados or i in self.marcados
            self._marca(x, y, radio, color if marcado else mezclar(color, c['superficie'], self.opacidad),
                        self._simbolo(i), relleno=not marcado)
            if self.nombres.get():
                self.lienzo.create_text(x + radio + 2, y, text=self.etiquetas[i], anchor='w',
                                        fill=c['tenue'], font=(tema.FUENTE, 7))
        return caja

    def _simbolo(self, i):
        return self.simbolos[i] if i < len(self.simbolos) else 'circulo'

    def _dibujar3d(self, c):
        """Los puntos lejanos primero y más pequeños: es lo único que distingue el fondo del frente."""
        limites = self._limites_datos()
        salida = grafico.ejes3d(self.lienzo, tuple(limites), tuple(self.angulos),
                                self.titulos, self.zoom3d)
        if salida is None:
            return None
        proyectar, caja = salida
        xy, profundidad = proyectar(self.puntos)
        self._xy = np.asarray(xy, float)
        visibles = self.visibles()
        rango = max(float(np.ptp(profundidad)), 1e-12)
        base = max(1.6, self.tam_punto/2 - 1)
        for i in sorted(visibles, key=lambda j: profundidad[j]):
            cerca = (profundidad[i] - profundidad.min())/rango
            radio = base*(0.75 + 0.5*cerca)
            x, y = xy[i]
            color = self.colores.get(self.grupos[i], c['acento'])
            if i in self.seleccion:
                self.lienzo.create_oval(x - radio - 4, y - radio - 4, x + radio + 4, y + radio + 4,
                                        outline=c['acento'], width=2)
            marcado = self.etiquetas[i] in self.marcados or i in self.marcados
            self._marca(x, y, radio, color if marcado else mezclar(color, c['superficie'], self.opacidad),
                        self._simbolo(i), relleno=not marcado)
            if self.nombres.get():
                self.lienzo.create_text(x + radio + 2, y, text=self.etiquetas[i], anchor='w',
                                        fill=c['tenue'], font=(tema.FUENTE, 7))
        return caja

    def _leyenda(self, caja, c):
        """Como la del dashboard: un clic en una entrada esconde o devuelve ese grupo."""
        import tkinter.font as tkfont

        try:
            medir = tkfont.Font(font=(tema.FUENTE, 8)).measure
        except Exception:
            def medir(s):
                return 6*len(s)
        x0, y0, x1, _y1 = caja
        cx, cy = x0 + 8, y0 + 12
        nombres = sorted(set(self.grupos))
        # Un fondo detrás, porque la leyenda cae encima del relleno de las elipses y sin él no se lee.
        filas = 1 + sum(1 for _ in nombres)//6 + (1 if self.formas else 0)
        self.lienzo.create_rectangle(x0 + 2, y0 + 3, x1 - 2, y0 + 5 + 16*filas,
                                     fill=c['superficie'], outline=c['linea'], width=1)
        for i, g in enumerate(nombres):
            ancho = 14 + medir(g) + 16
            if cx + ancho > x1 - 4 and cx > x0 + 8:
                cx, cy = x0 + 8, cy + 16
                if cy > y0 + 12 + 16*2:
                    self.lienzo.create_text(cx, cy, text=f'… y {len(nombres) - i} más', anchor='w',
                                            fill=c['tenue'], font=(tema.FUENTE, 8))
                    return
            apagado = g in self.ocultos
            color = self.colores.get(g, c['acento'])
            self.lienzo.create_rectangle(cx, cy - 4, cx + 9, cy + 5,
                                         fill='' if apagado else color, outline=color)
            self.lienzo.create_text(cx + 14, cy, text=g, anchor='w',
                                    fill=c['tenue'] if apagado else c['tinta'], font=(tema.FUENTE, 8))
            self._cajas_leyenda.append(((cx - 2, cy - 7, cx + 14 + medir(g) + 2, cy + 7), g))
            cx += ancho
        if self.formas:
            cx, cy = x0 + 8, cy + 16
            for valor, simbolo in self.formas:
                self._marca(cx + 4, cy, 4, c['tenue'], simbolo)
                self.lienzo.create_text(cx + 14, cy, text=valor, anchor='w', fill=c['tenue'],
                                        font=(tema.FUENTE, 8))
                cx += 14 + medir(valor) + 16

    def _texto_info(self):
        partes = []
        if self.seleccion:
            partes.append(f'{len(self.seleccion)} seleccionado'
                          f'{"s" if len(self.seleccion) != 1 else ""}')
        if self.ocultos:
            partes.append(f'{len(self.ocultos)} grupo{"s" if len(self.ocultos) != 1 else ""} oculto'
                          f'{"s" if len(self.ocultos) != 1 else ""}')
        if self.en_3d():
            partes.append('arrastra para girar')
        elif self.vista is not None:
            partes.append('vista acercada')
        self.info.configure(text=' · '.join(partes))


def _ayuda(widget, texto):
    """Un rótulo que aparece al dejar el cursor encima, porque los botones son solo un símbolo."""
    estado = {}

    def entrar(_e):
        ventana = tk.Toplevel(widget)
        ventana.wm_overrideredirect(True)
        c = tema.colores()
        tk.Label(ventana, text=texto, background=c['superficie'], foreground=c['tinta'],
                 font=(tema.FUENTE, 8), borderwidth=1, relief='solid', padx=4).pack()
        ventana.wm_geometry(f'+{widget.winfo_rootx()}+{widget.winfo_rooty() + widget.winfo_height() + 2}')
        estado['v'] = ventana

    def salir(_e):
        if 'v' in estado:
            estado.pop('v').destroy()

    widget.bind('<Enter>', entrar)
    widget.bind('<Leave>', salir)
    widget.bind('<ButtonPress>', salir)
